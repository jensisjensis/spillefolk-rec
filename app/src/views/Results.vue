<template>
    <div>
        <v-container
            v-if="lastResults.length"
            class="viewContainerWrapper"
        >
            <h1 class="my-2">
                Results
            </h1>

            <v-list class="resultsTable">
                <ResultRow
                    v-for="(result, index) in lastResults"
                    :key="getResultKey(result, `local-${index}`)"
                    :setting="result.setting || {}"
                    :display-name="result.display_name || result.displayName"
                    :aliases="result.aliases || []"
                    :setting-i-d="getSettingID(result)"
                    :score="result.score"
                />
            </v-list>

            <section
                v-if="externalResults.length || externalSearchError"
                class="external-results"
            >
                <h2 class="my-2">
                    Additional matches from Abctransposer
                </h2>

                <p
                    v-if="externalSearchError"
                    class="external-error"
                >
                    {{ externalSearchError }}
                </p>

                <v-list
                    v-if="externalResults.length"
                    class="resultsTable"
                >
                    <ResultRow
                        v-for="(result, index) in externalResults"
                        :key="getResultKey(result, `external-${index}`)"
                        :setting="result.setting || {}"
                        :display-name="result.display_name || result.displayName"
                        :aliases="result.aliases || []"
                        :setting-i-d="getSettingID(result)"
                        :score="result.score"
                        :result-url="getAbctransposerUrl(result)"
                    />
                </v-list>
            </section>

            <section
                v-if="folkwikiResults.length || folkwikiSearchError"
                class="external-results"
            >
                <h2 class="my-2">
                    Additional matches from Folkwiki
                </h2>

                <p
                    v-if="folkwikiSearchError"
                    class="external-error"
                >
                    {{ folkwikiSearchError }}
                </p>

                <v-list
                    v-if="folkwikiResults.length"
                    class="resultsTable"
                >
                    <ResultRow
                        v-for="(result, index) in folkwikiResults"
                        :key="getResultKey(result, `folkwiki-${index}`)"
                        :setting="result.setting || {}"
                        :display-name="result.display_name || result.displayName || ''"
                        :aliases="result.aliases || []"
                        :setting-i-d="getSettingID(result)"
                        :score="result.score"
                        :result-url="getFolkwikiUrl(result)"
                        source="folkwiki"
                    />
                </v-list>
            </section>
        </v-container>

        <v-container v-else>
            <h1 class="my-2">
                Results
            </h1>

            <div
                v-if="lastContour !== null"
                class="contour-debug"
            >
                <strong>Contour (Debug):</strong>
                <pre>{{ lastContour }}</pre>
            </div>

            <p>
                Record audio to search the melody database.
            </p>

            <section
                v-if="externalResults.length || externalSearchError"
                class="external-results"
            >
                <h2 class="my-2">
                    Additional matches from Abctransposer
                </h2>

                <p
                    v-if="externalSearchError"
                    class="external-error"
                >
                    {{ externalSearchError }}
                </p>

                <v-list
                    v-if="externalResults.length"
                    class="resultsTable"
                >
                    <ResultRow
                        v-for="(result, index) in externalResults"
                        :key="getResultKey(result, `external-${index}`)"
                        :setting="result.setting || {}"
                        :display-name="result.display_name || result.displayName"
                        :aliases="result.aliases || []"
                        :setting-i-d="getSettingID(result)"
                        :score="result.score"
                        :result-url="getAbctransposerUrl(result)"
                    />
                </v-list>
            </section>

            <section
                v-if="folkwikiResults.length || folkwikiSearchError"
                class="external-results"
            >
                <h2 class="my-2">
                    Additional matches from Folkwiki
                </h2>

                <p
                    v-if="folkwikiSearchError"
                    class="external-error"
                >
                    {{ folkwikiSearchError }}
                </p>

                <v-list
                    v-if="folkwikiResults.length"
                    class="resultsTable"
                >
                    <ResultRow
                        v-for="(result, index) in folkwikiResults"
                        :key="getResultKey(result, `folkwiki-${index}`)"
                        :setting="result.setting || {}"
                        :display-name="result.display_name || result.displayName || ''"
                        :aliases="result.aliases || []"
                        :setting-i-d="getSettingID(result)"
                        :score="result.score"
                        :result-url="getFolkwikiUrl(result)"
                        source="folkwiki"
                    />
                </v-list>
            </section>
        </v-container>

        <iframe
            v-if="!isEmbedded"
            ref="transposerFrame"
            title="Abctransposer contour search"
            src="https://www.abctransposer.de/mic.html"
            class="hidden-search-frame"
            tabindex="-1"
            aria-hidden="true"
        />

        <iframe
            v-if="!isEmbedded"
            ref="folkwikiFrame"
            title="Folkwiki contour search"
            src="https://jensisjensis.github.io/folkwiki-rec/"
            class="hidden-search-frame"
            tabindex="-1"
            aria-hidden="true"
        />
    </div>
</template>

<script>
import ResultRow from '@/components/ResultRow';
import store from '@/services/store';
import { tuneUrl } from '@/js/tuneUrl';

const TRANSPOSER_ORIGIN = 'https://www.abctransposer.de';
const FOLKWIKI_ORIGIN = 'https://jensisjensis.github.io';

export default {
    name: 'SearchesView',

    components: {
        ResultRow,
    },

    data() {
        return {
            lastResults: store.state.lastResults || [],
            lastContour: store.state.lastContour,

            // Avoid nesting further search iframes if this view is itself
            // embedded in another application.
            isEmbedded: window.parent !== window,

            // Existing Abctransposer search state.
            externalResults: [],
            externalSearchError: '',
            transposerReady: false,
            transposerRequestId: null,
            folkwikiResultsReady: false,

            // Separate Folkwiki search state.
            folkwikiResults: [],
            folkwikiSearchError: '',
            folkwikiReady: false,
            folkwikiRequestId: null,
        };
    },

    watch: {
        lastResults: {
            deep: true,
            handler() {
                if (this.folkwikiResultsReady) {
                    this.sendFolkwikiResultsToIframe();
                }

                this.sendFolkwikiResultsToParent();
            },
        },
    },

    created() {
        window.addEventListener(
            'message',
            this.handleTransposerMessage,
        );

        window.addEventListener(
            'message',
            this.handleFolkwikiMessage,
        );
    },

    mounted() {
        this.sendFolkwikiResultsToParent();
    },

    beforeDestroy() {
        window.removeEventListener(
            'message',
            this.handleTransposerMessage,
        );

        window.removeEventListener(
            'message',
            this.handleFolkwikiMessage,
        );
    },

    methods: {
        getSettingID(result) {
            const setting =
                result && result.setting
                    ? result.setting
                    : {};

            const settingID =
                result.settingID !== undefined && result.settingID !== null
                    ? result.settingID
                    : result.setting_id !== undefined &&
                      result.setting_id !== null
                        ? result.setting_id
                        : setting.tune_id;

            return settingID !== undefined && settingID !== null
                ? String(settingID)
                : null;
        },

        getResultKey(result, fallback) {
            const settingID = this.getSettingID(result);
            const tuneID =
                result &&
                result.setting &&
                result.setting.tune_id;

            return settingID || tuneID || fallback;
        },

        getAbctransposerUrl(result) {
            const setting = result && result.setting;

            if (!setting || !setting.tunebook) {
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
            } else if (
                setting.index !== undefined &&
                setting.index !== null
            ) {
                params.set('tune', setting.index);
            } else {
                return null;
            }

            return `${TRANSPOSER_ORIGIN}/index.php?${params.toString()}`;
        },

        getFolkwikiUrl(result) {
            if (!result || typeof result !== 'object') {
                return null;
            }

            const setting = result.setting || {};
            const directUrl =
                result.url ||
                result.externalUrl ||
                result.external_url ||
                setting.url;

            if (typeof directUrl === 'string' && directUrl.trim()) {
                try {
                    const parsedUrl = new URL(directUrl);

                    if (
                        parsedUrl.protocol === 'https:' ||
                        parsedUrl.protocol === 'http:'
                    ) {
                        return parsedUrl.href;
                    }
                } catch (error) {
                    // Ignore invalid or relative URLs and try the ID fallback.
                }
            }

            const settingID = this.getSettingID(result);

            return settingID
                ? tuneUrl(String(settingID))
                : null;
        },

        getResultsPayload() {
            return (this.lastResults || []).map((result) => {
                const setting = result.setting || {};
                const settingID = this.getSettingID(result);

                return {
                    setting,
                    display_name:
                        result.display_name ||
                        result.displayName ||
                        '',
                    aliases: Array.isArray(result.aliases)
                        ? result.aliases
                        : [],
                    score: typeof result.score === 'number'
                        ? result.score
                        : null,
                    settingID,
                    url: settingID
                        ? tuneUrl(String(settingID))
                        : '',
                };
            });
        },

        handleTransposerMessage(event) {
            const frame = this.$refs.transposerFrame;

            if (event.origin !== TRANSPOSER_ORIGIN) return;
            if (!frame || event.source !== frame.contentWindow) return;

            const message = event.data;
            if (!message || typeof message !== 'object') return;

            if (
                message.type ===
                'abctransposer:ready-for-folkwiki-results'
            ) {
                this.folkwikiResultsReady = true;
                this.sendFolkwikiResultsToIframe();
                return;
            }

            if (message.type === 'folkwiki:ready') {
                this.transposerReady = true;
                this.sendContourToIframe();
                return;
            }

            if (message.requestId !== this.transposerRequestId) return;

            if (
                message.type === 'folkwiki:results' &&
                Array.isArray(message.results)
            ) {
                this.externalResults = message.results;
                this.externalSearchError = '';
                return;
            }

            if (message.type === 'folkwiki:error') {
                this.externalSearchError =
                    message.error || 'Abctransposer search failed';
            }
        },

        handleFolkwikiMessage(event) {
            const frame = this.$refs.folkwikiFrame;

            // Both apps use the GitHub Pages origin, so also verify that the
            // message came from this exact Folkwiki iframe.
            if (event.origin !== FOLKWIKI_ORIGIN) return;
            if (!frame || event.source !== frame.contentWindow) return;

            const message = event.data;
            if (!message || typeof message !== 'object') return;

            if (
                message.type ===
                'folkwiki:ready-for-abctransposer-search'
            ) {
                this.folkwikiReady = true;
                this.sendContourToFolkwiki();
                return;
            }

            if (message.requestId !== this.folkwikiRequestId) return;

            if (
                message.type === 'abctransposer:results' &&
                Array.isArray(message.results)
            ) {
                this.folkwikiResults = message.results;
                this.folkwikiSearchError = '';
                return;
            }

            if (
