export function tuneUrl(settingId) {
    if (settingId === undefined || settingId === null) {
        return null;
    }

    return 'https://www.spillefolk.dk/nodesamling/visnode.php?key=' +
        encodeURIComponent(String(settingId));
}
