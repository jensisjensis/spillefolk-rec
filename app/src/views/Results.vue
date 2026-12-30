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
                    v-for="(result, index) in displayedResults"
                    :key="getResultKey(result, `local-${index}`)"
                    :setting="result.setting || {}"
                    :display-name="result.display_name || result.displayName || ''"
                    :aliases="Array.isArray(result.aliases) ? result.aliases : []"
                    :setting-i-d="getSettingID(result)"
                    :score="result.score"
                    source="spillefolk"
                />
            </v-list>

            <section
                v-if="externalResults.length || externalSearchError"
                class="external-results"
            >
                <h2 class="my-2">
                    Additional matches from
                    <span class="external-source-name">Abctransposer</span>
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
                        v-for="(result, index) in displayedExternalResults"
                        :key="getResultKey(result, `external-${index}`)"
                        :setting="result.setting || {}"
                        :display-name="result.display_name || result.displayName || ''"
                        :aliases="Array.isArray(result.aliases) ? result.aliases : []"
                        :setting-i-d="getSettingID(result)"
                        :score="result.score"
                        :result-url="getAbctransposerUrl(result)"
                        source="abctransposer"
                    />
                </v-list>
            </section>

            <section
                v-if="folkwikiResults.length || folkwikiSearchError"
                class="external-results"
            >
                <h2 class="my-2">
                    Additional matches from
                    <span class="external-source-name">Folkwiki</span>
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
                        v-for="(result, index) in displayedFolkwikiResults"
                        :key="getResultKey(result, `folkwiki-${index}`)"
                        :setting="result.setting || {}"
                        :display-name="result.display_name || result.displayName || ''"
                        :aliases="Array.isArray(result.aliases) ? result.aliases : []"
                        :setting-i-d="getFolkwikiSettingID(result)"
                        :score="result.score"
                        :result-url="getFolkwikiUrl(result)"
                        source="folkwiki"
                    />
                </v-list>
            </section>

            <section
                v-if="akkerboomResults.length || akkerboomSearchError"
                class="external-results"
            >
                <h2 class="my-2">
                    Additional matches from
                    <span class="external-source-name">Akkerboom Spelmanslag</span>
                </h2>

                <p
                    v-if="akkerboomSearchError"
                    class="external-error"
                >
                    {{ akkerboomSearchError }}
                </p>

                <v-list
                    v-if="akkerboomResults.length"
                    class="resultsTable"
                >
                    <ResultRow
                        v-for="(result, index) in displayedAkkerboomResults"
                        :key="getResultKey(result, `akkerboom-${index}`)"
                        :setting="result.setting || {}"
                        :display-name="result.display_name || result.displayName || ''"
                        :aliases="Array.isArray(result.aliases) ? result.aliases : []"
                        :setting-i-d="getSettingID(result)"
                        :score="result.score"
                        :result-url="getAkkerboomUrl(result)"
                        source="akkerboom"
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

            <p v-if="lastSearchType === 'name' && lastNameQuery">
                No local name matches found for "{{ lastNameQuery }}".
            </p>

            <p v-else>
                Record audio to search the melody database.
            </p>

            <section
                v-if="externalResults.length || externalSearchError"
                class="external-results"
            >
                <h2 class="my-2">
                    Additional matches from
                    <span class="external-source-name">Abctransposer</span>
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
                        v-for="(result, index) in displayedExternalResults"
                        :key="getResultKey(result, `external-${index}`)"
                        :setting="result.setting || {}"
                        :display-name="result.display_name || result.displayName || ''"
                        :aliases="Array.isArray(result.aliases) ? result.aliases : []"
                        :setting-i-d="getSettingID(result)"
                        :score="result.score"
                        :result-url="getAbctransposerUrl(result)"
                        source="abctransposer"
                    />
                </v-list>
            </section>

            <section
                v-if="folkwikiResults.length || folkwikiSearchError"
                class="external-results"
            >
                <h2 class="my-2">
                    Additional matches from
                    <span class="external-source-name">Folkwiki</span>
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
                        v-for="(result, index) in displayedFolkwikiResults"
                        :key="getResultKey(result, `folkwiki-${index}`)"
                        :setting="result.setting || {}"
                        :display-name="result.display_name || result.displayName || ''"
                        :aliases="Array.isArray(result.aliases) ? result.aliases : []"
                        :setting-i-d="getFolkwikiSettingID(result)"
                        :score="result.score"
                        :result-url="getFolkwikiUrl(result)"
                        source="folkwiki"
                    />
                </v-list>
            </section>

            <section
                v-if="akkerboomResults.length || akkerboomSearchError"
                class="external-results"
            >
                <h2 class="my-2">
                    Additional matches from
                    <span class="external-source-name">Akkerboom</span>
                </h2>

                <p
                    v-if="akkerboomSearchError"
                    class="external-error"
                >
                    {{ akkerboomSearchError }}
                </p>

                <v-list
                    v-if="akkerboomResults.length"
                    class="resultsTable"
                >
                    <ResultRow
                        v-for="(result, index) in displayedAkkerboomResults"
                        :key="getResultKey(result, `akkerboom-${index}`)"
                        :setting="result.setting || {}"
                        :display-name="result.display_name || result.displayName || ''"
                        :aliases="Array.isArray(result.aliases) ? result.aliases : []"
                        :setting-i-d="getSettingID(result)"
                        :score="result.score"
                        :result-url="getAkkerboomUrl(result)"
                        source="akkerboom"
                    />
                </v-list>
            </section>
        </v-container>

        <iframe
            v-if="!isEmbedded"
            ref="transposerFrame"
            title="Abctransposer contour and name search"
            src="https://www.abctransposer.de/mic.html"
            class="hidden-search-frame"
            tabindex="-1"
            aria-hidden="true"
        />

        <iframe
            v-if="!isEmbedded"
            ref="folkwikiFrame"
            title="Folkwiki contour and name search"
            src="https://jensisjensis.github.io/folkwiki-rec/"
            class="hidden-search-frame"
            tabindex="-1"
            aria-hidden="true"
        />

        <iframe
            v-if="!isEmbedded"
            ref="akkerboomFrame"
            title="Akkerboom contour and name search"
            src="https://jensisjensis.github.io/akkerboom-rec/"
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
const GITHUB_PAGES_ORIGIN = 'https://jensisjensis.github.io';
const FOLKWIKI_ORIGIN = GITHUB_PAGES_ORIGIN;

export default {
    name: 'SearchesView',

    components: {
        ResultRow,
    },

    data() {
        return {
            lastResults: Array.isArray(store.state.lastResults)
                ? store.state.lastResults
                : [],
            lastContour: store.state.lastContour,
            lastSearchType: store.state.lastSearchType || '',
            lastNameQuery: typeof store.state.lastNameQuery === 'string'
                ? store.state.lastNameQuery
                : '',

            // Do not create nested search if this view is itself embedded.
            isEmbedded: window.parent !== window,

            // Abctransposer search state.
            externalResults: [],
            externalSearchError: '',
            transposerReady: false,
            transposerRequestId: null,
            transposerNameRequestId: null,
            folkwikiResultsReady: false,

            // Folkwiki search state.
            folkwikiResults: [],
            folkwikiSearchError: '',
            folkwikiReady: false,
            folkwikiRequestId: null,
            folkwikiNameRequestId: null,

            // Akkerboom search state.
            akkerboomResults: [],
            akkerboomSearchError: '',
            akkerboomReady: false,
            akkerboomRequestId: null,
            akkerboomNameRequestId: null,
        };
    },

    computed: {
        displayedResults() {
            return this.lastSearchType === 'name'
                ? this.lastResults
                : this.lastResults.slice(0, 3);
        },

        displayedExternalResults() {
            return this.lastSearchType === 'name'
                ? this.externalResults
                : this.externalResults.slice(0, 3);
        },

        displayedFolkwikiResults() {
            return this.lastSearchType === 'name'
                ? this.folkwikiResults
                : this.folkwikiResults.slice(0, 3);
        },

        displayedAkkerboomResults() {
            return this.lastSearchType === 'name'
                ? this.akkerboomResults
                : this.akkerboomResults.slice(0, 3);
        },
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

        window.addEventListener(
            'message',
            this.handleAkkerboomMessage,
        );
    },

    mounted() {
        this.sendFolkwikiResultsToParent();
        this.startExternalSearches();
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

        window.removeEventListener(
            'message',
            this.handleAkkerboomMessage,
        );
    },

    methods: {
        startExternalSearches() {
            if (this.isEmbedded) {
                return;
            }

            if (
                this.lastSearchType === 'name' &&
                this.lastNameQuery.trim()
            ) {
                this.externalResults = [];
                this.externalSearchError = '';
                this.folkwikiResults = [];
                this.folkwikiSearchError = '';
                this.akkerboomResults = [];
                this.akkerboomSearchError = '';

                this.sendNameSearchToTransposer();
                this.sendNameSearchToFolkwiki();
                this.sendNameSearchToAkkerboom();
                return;
            }

            if (
                typeof this.lastContour === 'string' &&
                this.lastContour.trim()
            ) {
                this.sendContourToTransposer();
                this.sendContourToFolkwiki();
                this.sendContourToAkkerboom();
            }
        },

        getSettingID(result) {
            if (!result || typeof result !== 'object') {
                return null;
            }

            const setting = result.setting || {};

            const settingID =
                result.settingID !== undefined && result.settingID !== null
                    ? result.settingID
                    : result.setting_id !== undefined &&
                      result.setting_id !== null
                        ? result.setting_id
                        : setting.settingID !== undefined &&
                          setting.settingID !== null
                            ? setting.settingID
                            : setting.setting_id !== undefined &&
                              setting.setting_id !== null
                                ? setting.setting_id
                                : setting.tune_id;

            return settingID !== undefined && settingID !== null
                ? String(settingID)
                : null;
        },

        getFolkwikiSettingID(result) {
            if (!result || typeof result !== 'object') {
                return null;
            }

            const setting = result.setting || {};
            const candidates = [
                setting.setting_id,
                setting.settingID,
                result.setting_id,
                result.settingID,
            ];

            for (const candidate of candidates) {
                if (
                    typeof candidate !== 'string' &&
                    typeof candidate !== 'number'
                ) {
                    continue;
                }

                const settingID = String(candidate).trim();

                if (/^\d+$/.test(settingID)) {
                    return settingID;
                }
            }

            return null;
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

            // Prefer the numeric Folkwiki page ID over any slug URL.
            const settingID = this.getFolkwikiSettingID(result);

            if (settingID) {
                return `https://www.folkwiki.se/Musik/${encodeURIComponent(
                    settingID,
                )}`;
            }

            // Accept only an existing Folkwiki URL whose final path segment
            // is already numeric. Do not return a slug URL.
            const setting = result.setting || {};
            const candidates = [
                result.url,
                result.externalUrl,
                result.external_url,
                setting.url,
            ];

            for (const candidate of candidates) {
                if (
                    typeof candidate !== 'string' ||
                    !candidate.trim()
                ) {
                    continue;
                }

                try {
                    const parsedUrl = new URL(candidate.trim());
                    const isFolkwiki =
                        parsedUrl.hostname === 'www.folkwiki.se' ||
                        parsedUrl.hostname === 'folkwiki.se';
                    const isHttp =
                        parsedUrl.protocol === 'https:' ||
                        parsedUrl.protocol === 'http:';
                    const match = parsedUrl.pathname.match(
                        /^\/Musik\/(\d+)\/?$/,
                    );

                    if (isHttp && isFolkwiki && match) {
                        return `https://www.folkwiki.se/Musik/${match[1]}`;
                    }
                } catch (error) {
                    // Ignore invalid URLs.
                }
            }

            return null;
        },

        getAkkerboomUrl(result) {
            if (!result || typeof result !== 'object') {
                return null;
            }

            const setting = result.setting || {};
            const directUrl =
                result.url ||
                result.resultUrl ||
                result.result_url ||
                result.externalUrl ||
                result.external_url ||
                result.pageUrl ||
                result.page_url ||
                setting.url ||
                setting.externalUrl ||
                setting.external_url ||
                setting.pageUrl ||
                setting.page_url;

            if (typeof directUrl !== 'string' || !directUrl.trim()) {
                return null;
            }

            try {
                const parsedUrl = new URL(directUrl.trim());

                if (
                    parsedUrl.protocol === 'https:' ||
                    parsedUrl.protocol === 'http:'
                ) {
                    return parsedUrl.href;
                }
            } catch (error) {
                // Ungültige oder relative URL nicht als Ergebnislink verwenden.
            }

            return null;
        },

        getResultsPayload() {
            const results = Array.isArray(this.lastResults)
                ? this.lastResults
                : [];

            return results.map((result) => {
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
                    source: 'spillefolk',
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

            if (
                message.type === 'folkwiki:ready' ||
                message.type === 'abctransposer:ready-for-search'
            ) {
                this.transposerReady = true;
                this.sendContourToTransposer();
                this.sendNameSearchToTransposer();
                return;
            }

            if (
                this.transposerNameRequestId &&
                message.requestId === this.transposerNameRequestId
            ) {
                if (
                    message.type === 'abctransposer:name-results' &&
                    Array.isArray(message.results)
                ) {
                    this.externalResults = message.results;
                    this.externalSearchError = '';
                    return;
                }

                if (message.type === 'abctransposer:name-error') {
                    this.externalSearchError =
                        message.error ||
                        'Abctransposer name search failed';
                    return;
                }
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
                this.sendNameSearchToFolkwiki();
                return;
            }

            if (
                this.folkwikiNameRequestId &&
                message.requestId === this.folkwikiNameRequestId
            ) {
                if (
                    message.type === 'folkwiki:name-results' &&
                    Array.isArray(message.results)
                ) {
                    this.folkwikiResults = message.results;
                    this.folkwikiSearchError = '';
                    return;
                }

                if (message.type === 'folkwiki:name-error') {
                    this.folkwikiSearchError =
                        message.error || 'Folkwiki name search failed';
                    return;
                }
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

            if (message.type === 'abctransposer:error') {
                this.folkwikiSearchError =
                    message.error || 'Folkwiki search failed';
            }
        },

        handleAkkerboomMessage(event) {
            const frame = this.$refs.akkerboomFrame;

            // Die Apps teilen sich eine Origin; daher zusätzlich
            // das konkrete iframe prüfen.
            if (event.origin !== GITHUB_PAGES_ORIGIN) return;
            if (!frame || event.source !== frame.contentWindow) return;

            const message = event.data;
            if (!message || typeof message !== 'object') return;

            if (
                message.type ===
                    'folkwiki:ready-for-abctransposer-search' ||
                message.type === 'akkerboom:ready-for-search'
            ) {
                this.akkerboomReady = true;
                this.sendContourToAkkerboom();
                this.sendNameSearchToAkkerboom();
                return;
            }

            if (
                this.akkerboomNameRequestId &&
                message.requestId === this.akkerboomNameRequestId
            ) {
                if (
                    message.type === 'akkerboom:name-results' &&
                    Array.isArray(message.results)
                ) {
                    this.akkerboomResults = message.results;
                    this.akkerboomSearchError = '';
                    return;
                }

                if (message.type === 'akkerboom:name-error') {
                    this.akkerboomSearchError =
                        message.error || 'Akkerboom name search failed';
                    return;
                }
            }

            if (message.requestId !== this.akkerboomRequestId) return;

            if (
                message.type === 'abctransposer:results' &&
                Array.isArray(message.results)
            ) {
                this.akkerboomResults = message.results;
                this.akkerboomSearchError = '';
                return;
            }

            if (message.type === 'abctransposer:error') {
                this.akkerboomSearchError =
                    message.error || 'Akkerboom search failed';
            }
        },

        sendFolkwikiResultsToIframe() {
            const frame = this.$refs.transposerFrame;

            if (!frame || !frame.contentWindow) return;

            frame.contentWindow.postMessage(
                {
                    type: 'folkwiki:additional-results',
                    results: this.getResultsPayload(),
                },
                TRANSPOSER_ORIGIN,
            );
        },

        sendFolkwikiResultsToParent() {
            if (!this.isEmbedded || window.parent === window) return;

            window.parent.postMessage(
                {
                    type: 'folkwiki:additional-results',
                    results: this.getResultsPayload(),
                },
                TRANSPOSER_ORIGIN,
            );
        },

        sendContourToTransposer() {
            if (!this.transposerReady) return;
            if (this.transposerRequestId) return;
            if (this.lastSearchType === 'name') return;

            if (
                typeof this.lastContour !== 'string' ||
                !this.lastContour.trim()
            ) {
                return;
            }

            const frame = this.$refs.transposerFrame;
            if (!frame || !frame.contentWindow) return;

            this.transposerRequestId =
                `${Date.now()}-${Math.random().toString(36).slice(2)}`;

            frame.contentWindow.postMessage(
                {
                    type: 'folkwiki:search',
                    requestId: this.transposerRequestId,
                    contour: this.lastContour.trim(),
                },
                TRANSPOSER_ORIGIN,
            );
        },

        sendContourToFolkwiki() {
            if (!this.folkwikiReady) return;
            if (this.folkwikiRequestId) return;
            if (this.lastSearchType === 'name') return;

            if (
                typeof this.lastContour !== 'string' ||
                !this.lastContour.trim()
            ) {
                return;
            }

            const frame = this.$refs.folkwikiFrame;
            if (!frame || !frame.contentWindow) return;

            this.folkwikiRequestId =
                `${Date.now()}-${Math.random().toString(36).slice(2)}`;

            frame.contentWindow.postMessage(
                {
                    type: 'abctransposer:search',
                    requestId: this.folkwikiRequestId,
                    contour: this.lastContour.trim(),
                },
                FOLKWIKI_ORIGIN,
            );
        },

        sendContourToAkkerboom() {
            if (!this.akkerboomReady) return;
            if (this.akkerboomRequestId) return;
            if (this.lastSearchType === 'name') return;

            if (
                typeof this.lastContour !== 'string' ||
                !this.lastContour.trim()
            ) {
                return;
            }

            const frame = this.$refs.akkerboomFrame;
            if (!frame || !frame.contentWindow) return;

            this.akkerboomRequestId =
                `${Date.now()}-${Math.random().toString(36).slice(2)}`;

            frame.contentWindow.postMessage(
                {
                    type: 'abctransposer:search',
                    requestId: this.akkerboomRequestId,
                    contour: this.lastContour.trim(),
                },
                GITHUB_PAGES_ORIGIN,
            );
        },

        sendNameSearchToTransposer() {
            if (!this.transposerReady) return;
            if (this.transposerNameRequestId) return;
            if (this.lastSearchType !== 'name') return;

            const query = this.lastNameQuery.trim();
            if (!query) return;

            const frame = this.$refs.transposerFrame;
            if (!frame || !frame.contentWindow) return;

            this.transposerNameRequestId =
                `${Date.now()}-${Math.random().toString(36).slice(2)}`;

            frame.contentWindow.postMessage(
                {
                    type: 'akkerboom:name-search',
                    requestId: this.transposerNameRequestId,
                    query,
                },
                TRANSPOSER_ORIGIN,
            );
        },

        sendNameSearchToFolkwiki() {
            if (!this.folkwikiReady) return;
            if (this.folkwikiNameRequestId) return;
            if (this.lastSearchType !== 'name') return;

            const query = this.lastNameQuery.trim();
            if (!query) return;

            const frame = this.$refs.folkwikiFrame;
            if (!frame || !frame.contentWindow) return;

            this.folkwikiNameRequestId =
                `${Date.now()}-${Math.random().toString(36).slice(2)}`;

            frame.contentWindow.postMessage(
                {
                    type: 'akkerboom:name-search',
                    requestId: this.folkwikiNameRequestId,
                    query,
                },
                FOLKWIKI_ORIGIN,
            );
        },

        sendNameSearchToAkkerboom() {
            if (!this.akkerboomReady) return;
            if (this.akkerboomNameRequestId) return;
            if (this.lastSearchType !== 'name') return;

            const query = this.lastNameQuery.trim();
            if (!query) return;

            const frame = this.$refs.akkerboomFrame;
            if (!frame || !frame.contentWindow) return;

            this.akkerboomNameRequestId =
                `${Date.now()}-${Math.random().toString(36).slice(2)}`;

            frame.contentWindow.postMessage(
                {
                    type: 'akkerboom:name-search',
                    requestId: this.akkerboomNameRequestId,
                    query,
                },
                GITHUB_PAGES_ORIGIN,
            );
        },
    },
};
</script>

<style scoped>
.resultsTableWrapper {
    display: block;
    max-width: min(90vh, 90vw);
}

.resultsTable > a:nth-child(odd) {
    background: #efefef;
}

.contour-debug {
    margin: 1rem 0;
    padding: 0.75rem;
    background: #f4f4f4;
    overflow-wrap: anywhere;
}

.contour-debug pre {
    white-space: pre-wrap;
    margin-bottom: 0;
}

.external-results {
    margin-top: 2rem;
}

.external-source-name {
    color: #d4135b;
}

.external-error {
    color: #b00020;
}

.hidden-search-frame {
    position: absolute;
    width: 1px;
    height: 1px;
    left: -10000px;
    border: 0;
}
</style>
