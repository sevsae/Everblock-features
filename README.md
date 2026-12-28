# Everblock features

Custom items, models, abilities and menus for [Everblock](https://github.com/sevsae/Everblock) servers. They are for
the normal Minecraft game: players don't install anything.

Features are kept apart from the app, so each one can be made and changed on its own.

> The app can't switch these on yet. That comes in a later Everblock version. Until then you can try them in a 26.3 or
> 26.4.1 world of your own, with two files from the
> [newest release](https://github.com/sevsae/Everblock-features/releases/latest): put the feature's zip in the world's
> `datapacks` folder, and `resources.zip`, which has everyone's models, in the game's `resourcepacks` folder.

## Make a feature

1. Download [`swift_blade.zip`](https://github.com/sevsae/Everblock-features/raw/main/features/swift_blade.zip), the
   example, and unpack it.
2. Choose an ID for yours, with small letters, digits and `_`, such as `fire_wand`. Use it everywhere the example
   says `swift_blade`: in the file names, the folder names and inside the files.
3. Change what you like:

   | | |
   |---|---|
   | `feature.json` | its name, description and creator, and the Minecraft versions you tried it on |
   | `data/<id>/` | what it does: recipes, loot, advancements, functions, dialogs |
   | `assets/<id>/` | how it looks and sounds: models, textures, sounds |

4. Zip it as `<id>.zip`, and try it in a world of your own.

It is a normal data pack and resource pack in one, so the [Minecraft Wiki](https://minecraft.wiki/w/Data_pack) covers
what the files can do. [Blockbench](https://www.blockbench.net) makes 3D models for it.

## Upload it

Open [`features`](https://github.com/sevsae/Everblock-features/tree/main/features), then **Add file > Upload files**,
choose your zip and commit. To change a feature, upload the zip again under the same name. A folder works as well as a
zip. If you aren't a member of this project, GitHub offers to propose the change instead.

GitHub then checks it and publishes it within a minute or so. If something is wrong, the
[Actions](https://github.com/sevsae/Everblock-features/actions) page shows a red cross and says what. That feature is
held back, or stays at its last good version, and the others aren't affected. The check finds broken and missing files.
It can't tell whether an ability works, so try it first.

## Rules

- Only upload models, textures and sounds you made yourself or are allowed to share. Everything here is public.
- Keep to your own ID. Files anywhere else are refused, except lists of functions to run in `data/minecraft/tags/`.
- A feature runs commands on every server that uses it. If you own this project, read what others propose before you
  accept it, and only make people members if you trust them.
