# Synology packages by run51

One **Package Center source** for the Synology packages (`.spk`, DSM 7) of these projects:

| Package | Project |
|---|---|
| **Emby Oppo integration** (`EmbyOppoIntegration`): the OPPO plugins for Emby Server from Package Center | [emby-oppo-remote](https://github.com/run51/emby-oppo-remote) |
| **OPPO USB Music** (`oppo-usb-music`): the OPPO UDP-205 as the DAC of a music system | [oppo-usb-music](https://github.com/run51/oppo-usb-music) |

## Add the source

1. **Package Center → Settings → Package Sources → Add**: name `run51`, location
   `https://run51.github.io/synology-packages/index.json`.
2. The packages are not signed by Synology: if Package Center does not show them, choose **Any publisher** in
   **Package Center → Settings → General → Trust Level**.
3. The packages then appear under **Community**, and their new versions under **Installed** like any other package.
   Each package's own README tells what it needs (OPPO USB Music needs Python 3.11 from SynoCommunity).

Only stable releases are listed: betas are installed by hand (**Manual Install**) from each project's Releases page.

**See a new version at once:** DSM keeps the source's list for a while. To reload it now, open **Package Center →
Settings → Package Sources**, edit the `run51` entry, add a space at the end of its **Name** and click **OK**: DSM trims
the space when saving and reloads the list immediately (tip from [AceOfSnakes](https://github.com/AceOfSnakes)).

## How it works

`index.json` is rebuilt every hour by a GitHub Actions workflow (`.github/workflows/index.yml`) from the latest stable
release of each project in `projects.json`: the release's `.spk` is downloaded to read its own `INFO` file (name,
version, description, dependencies), its icons, md5 and size, the downloads of its `.spk` across all releases
(`download_count`), and the release notes become the changelog shown by
Package Center (plain text). It is published on GitHub Pages only when something changed. The projects' own release
workflows do not write here, so no token is shared between repositories: adding a package is one entry in
`projects.json` (`overrides` replaces fields of the generated entry).

Suggested by [AceOfSnakes](https://github.com/AceOfSnakes), who made the Emby package and its first Package Center source
([emby-oppo-remote#5](https://github.com/run51/emby-oppo-remote/issues/5)).

The source `https://run51.github.io/emby-oppo-remote/index.json` (Emby Oppo integration only) stays in place.
