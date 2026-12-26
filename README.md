# OotD Campaign Wiki

The Polish wiki of an *Odyssey of the Dragonlords* D&D campaign: <https://ootd.klima-kar.pl/>.

Notes are in `content/`, the theme in `quartz*` and `site.json`; the site code is
[rpg-site](https://github.com/klima-kar/rpg-site), cloned next to this repo:

```bash
git clone https://github.com/klima-kar/rpg-site ../rpg-site
../rpg-site/build.sh . -- --serve   # http://localhost:8080
bin/verify                          # every check CI runs on the content
```
