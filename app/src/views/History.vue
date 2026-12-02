<template>
    <v-container class="viewContainerWrapper">
        <h1 class="my-2">
            History
        </h1>

        <v-list class="resultsTable">
            <HistoryRow
                v-for="(historyRow, index) in historyRowsProps"
                :key="`${historyRow.timestamp}-${index}`"
                :name="historyRow.name"
                :aliases="historyRow.aliases"
                :descriptor="historyRow.descriptor"
                :timestamp="historyRow.timestamp"
                :url="historyRow.url"
            />
        </v-list>
    </v-container>
</template>

<script>
import eventBus from '@/eventBus';
import store from '@/services/store';
import HistoryRow from '@/components/HistoryRow';
import utils from '@/js/utils';
import { tuneUrl } from '@/js/tuneUrl';

const TRANSPOSER_ORIGIN = 'https://www.abctransposer.de';
const FOLKWIKI_ORIGIN = 'https://www.folkwiki.se';

export default {
    name: 'HistoryView',

    components: {
        HistoryRow,
    },

    data() {
        return {
            historyItems: [],
            historyRowsProps: [],
        };
    },

    created() {
        eventBus.$emit('parentViewActivated');

        store.getHistoryItems()
            .then((historyItems) => {
                const items = Array.isArray(historyItems)
                    ? historyItems
                    : [];

                this.historyItems = items.filter(
                    historyItem =>
                        historyItem &&
                        historyItem.result &&
                        !historyItem.result.contour,
                );

                this.historyRowsProps = this.historyItems.map(
                    (historyItem) => {
                        const result = historyItem.result || {};
                        const setting = result.setting || {};
                        const url = this.getHistoryUrl(result, setting);

                        if (!url) {
                            console.warn(
                                '[History: keine URL erzeugt]',
                                { setting, result },
                            );
                        }

                        const aliases = Array.isArray(result.aliases)
                            ? result.aliases
                            : [];

                        return {
                            name: utils.parseDisplayableName(
                                result.displayName ||
                                result.display_name ||
                                '',
                            ),
                            aliases: aliases.map(alias =>
                                utils.parseDisplayableName(alias),
                            ),
                            descriptor:
                                utils.parseDisplayableDescription(setting),
                            timestamp: historyItem.timestamp,
                            url: url || '',
                        };
                    },
                );
            })
            .catch((error) => {
                console.error('[History: Einträge konnten nicht geladen werden]', error);
                this.historyItems = [];
                this.historyRowsProps = [];
            });
    },

    methods: {
        getDirectHistoryUrl(result, setting) {
            const possibleUrls = [
                result.url,
                result.externalUrl,
                result.external_url,
                setting.url,
            ];

            for (const candidate of possibleUrls) {
                if (typeof candidate !== 'string' || !candidate.trim()) {
                    continue;
                }

                try {
                    const parsedUrl = new URL(candidate);

                    if (
                        parsedUrl.protocol === 'https:' ||
                        parsedUrl.protocol === 'http:'
                    ) {
                        return parsedUrl.href;
                    }
                } catch (error) {
                    // Relative oder ungültige URLs nicht als History-Link nutzen.
                }
            }

            return null;
        },

        getHistorySource(result) {
            const source =
                result.source ||
                result.sourceName ||
                result.source_name ||
                result.provider ||
                '';

            return String(source).toLowerCase();
        },

        getSettingID(result, setting) {
            const settingID =
                result.settingID !== undefined && result.settingID !== null
                    ? result.settingID
                    : result.setting_id !== undefined &&
                      result.setting_id !== null
                        ? result.setting_id
                        : setting.tune_id;

            return settingID !== undefined && settingID !== null &&
                String(settingID).trim()
                ? String(settingID).trim()
                : null;
        },

        getAbctransposerUrl(setting) {
            if (!setting.tunebook) {
                return null;
            }

            const params = new URLSearchParams();
            params.set('tunebook', setting.tunebook);

            if (setting.group) {
                params.set('set', setting.group);

                if (
                    setting.settuneindex !== undefined &&
                    setting.settuneindex !== null
                ) {
                    params.set('settuneindex', setting.settuneindex);
                }

                return `${TRANSPOSER_ORIGIN}/index.php?${params.toString()}`;
            }

            if (setting.index !== undefined && setting.index !== null) {
                params.set('tune', setting.index);
                return `${TRANSPOSER_ORIGIN}/index.php?${params.toString()}`;
            }

            return null;
        },

        getFolkwikiUrl(result, setting) {
            const settingID = this.getSettingID(result, setting);

            if (!settingID) {
                return null;
            }

            return `${FOLKWIKI_ORIGIN}/Musik/${encodeURIComponent(settingID)}`;
        },

        getHistoryUrl(result, setting) {
            // Neue externe Treffer sollten ihre vollständige URL in der
            // History gespeichert haben. Diese hat Vorrang vor Fallbacks.
            const directUrl = this.getDirectHistoryUrl(result, setting);

            if (directUrl) {
                return directUrl;
            }

            const source = this.getHistorySource(result);

            // Folkwiki-IDs nicht als lokale Spillefolk-IDs interpretieren.
            if (source.includes('folkwiki')) {
                return this.getFolkwikiUrl(result, setting);
            }

            // Abctransposer-Einträge anhand der Tunebook-Daten auflösen.
            const abctransposerUrl = this.getAbctransposerUrl(setting);

            if (abctransposerUrl) {
                return abctransposerUrl;
            }

            // Für lokale Spillefolk-Treffer den bisherigen App-Link verwenden.
            const settingID = this.getSettingID(result, setting);

            return settingID
                ? tuneUrl(settingID)
                : null;
        },
    },
};
</script>

<style scoped>
</style>
