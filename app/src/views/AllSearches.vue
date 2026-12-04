<template>
    <v-container class="viewContainerWrapper">
        <h1 class="my-2">
            Nordic search by recording
        </h1>

        <p>
            Here you find links to several interconnected tune searches.
            Each is a starting point - when searching by recording it will try to detect
            your tune on the respective page as quickly as possible.
            After that results from connected searches are displayed underneath - who knows - maybe
            you can find your tune there.
        </p>

        <iframe
            ref="allSearchesFrame"
            title="All Searches data"
            src="https://jensisjensis.github.io/spillefolk-rec/search-by-recording.html"
            class="hidden-search-frame"
            tabindex="-1"
            aria-hidden="true"
            @load="requestSearches"
        />

        <p v-if="searchesError" class="searches-error">
            {{ searchesError }}
        </p>

        <p v-else-if="!searchesLoaded">
            Loading searches…
        </p>

        <v-list
            v-else-if="searches.length"
            class="searches-list"
        >
            <v-list-item
                v-for="(search, index) in searches"
                :key="search.id || `${search.name}-${index}`"
                :href="search.url"
                target="_blank"
                rel="noopener noreferrer"
                class="search-link"
            >
                <v-list-item-content>
                    <v-list-item-title class="search-link-title">
                        {{ search.name }}
                    </v-list-item-title>
                </v-list-item-content>
            </v-list-item>
        </v-list>

        <p v-else-if="searchesLoaded">
            No searches are available.
        </p>
    </v-container>
</template>

<script>
const SEARCHES_DATA_ORIGIN = 'https://jensisjensis.github.io';

export default {
    name: 'AllSearchesView',

    data() {
        return {
            searches: [],
            searchesLoaded: false,
            searchesError: '',
            requestId: null,
        };
    },

    created() {
        window.addEventListener('message', this.handleSearchesMessage);
    },

    beforeDestroy() {
        window.removeEventListener('message', this.handleSearchesMessage);
    },

    methods: {
        requestSearches() {
            const frame = this.$refs.allSearchesFrame;

            if (!frame || !frame.contentWindow) {
                this.searchesError = 'The searches list could not be loaded.';
                return;
            }

            this.requestId =
                `allsearches-${Date.now()}-${Math.random().toString(36).slice(2)}`;

            frame.contentWindow.postMessage(
                {
                    type: 'allsearches:request',
                    requestId: this.requestId,
                },
                SEARCHES_DATA_ORIGIN,
            );
        },

        handleSearchesMessage(event) {
            const frame = this.$refs.allSearchesFrame;

            // Check both the origin and the exact iframe window.
            if (event.origin !== SEARCHES_DATA_ORIGIN) {
                return;
            }

            if (!frame || event.source !== frame.contentWindow) {
                return;
            }

            const message = event.data;

            if (
                !message ||
                message.type !== 'allsearches:response' ||
                message.requestId !== this.requestId ||
                !Array.isArray(message.searches)
            ) {
                return;
            }

            this.searches = message.searches
                .filter((search) => {
                    if (
                        !search ||
                        typeof search.name !== 'string' ||
                        typeof search.url !== 'string'
                    ) {
                        return false;
                    }

                    try {
                        const url = new URL(search.url);
                        return url.protocol === 'https:' ||
                            url.protocol === 'http:';
                    } catch (error) {
                        return false;
                    }
                })
                .map((search) => ({
                    id: search.id || search.name,
                    name: search.name,
                    url: search.url,
                }));

            this.searchesLoaded = true;
            this.searchesError = '';
        },
    },
};
</script>

<style scoped>
.hidden-search-frame {
    position: absolute;
    width: 1px;
    height: 1px;
    left: -10000px;
    border: 0;
}

.searches-list {
    margin-top: 1rem;
}

.search-link {
    height: auto;
    min-height: 48px;
    text-decoration: none;
}

.search-link:nth-child(odd) {
    background: #efefef;
}

.search-link ::v-deep .search-link-title {
    white-space: normal;
    overflow: visible;
    text-overflow: clip;
    overflow-wrap: anywhere;
    line-height: 1.4;
}

.searches-error {
    color: #b00020;
}
</style>
