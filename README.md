<p align="center"><img src="docs/assets/share.jpg" alt="Brawl & Seek: brawlers in plain sight on a purple map with green lakes" width="100%"></p>

# Brawl & Seek

My hide-and-seek mode for Brawl Stars. Stand still for a second and your brawler paints itself into the wall, floor, water or bush behind it. Move, and everyone can see you again.

**[See the whole concept, with a clip of a round](https://tessa-kerk.github.io/brawl-and-seek/)**

I had the idea in July 2026, got a new job, and came back to it in December. By then Brawl Stars had made their own Hide & Seek, which I love. This is where I was going with mine. It could have been a deck.

---

## Stand still and you're paint

| Standing in a bush | One second later | Gone |
|---|---|---|
| ![Leon in a bush](docs/assets/camo-1.webp) | ![Leon half painted](docs/assets/camo-2.webp) | ![Only a faint outline left](docs/assets/camo-3.webp) |

Your score slows down the longer you stay put, and a new hiding spot earns a bonus. Sooner or later you have to run for it.

---

## Get found and you switch sides

Anyone who's found joins the seekers. When the round ends, the map shows you where everyone was.

![The end-of-round map with every hiding spot marked](docs/assets/reveal.webp)

---

## Map Maker

Pick what players can hide in and how fast the paint works, then watch the same map play differently.

![The Map Maker view with its camouflage settings](docs/assets/map-maker.webp)

---

## Run it yourself

It's plain HTML, CSS and JavaScript, so there's nothing to build.

```sh
python -m http.server 8000
```

Open `http://127.0.0.1:8000/`. Move with WASD or the arrow keys, or drag on a phone held sideways. For Map Maker, add `?view=maker`.

| Folder | What's in it |
|---|---|
| `src/` | The game: movement, camouflage, seekers, rounds, drawing |
| `data/` | The map grid and the tuning numbers |
| `assets/` | Map art, brawler pictures, icons, fonts |
| `tools/` | Browser tests, plus the scripts that built the map layers |
| `docs/` | The concept page |

This is a prototype and I've stopped work on it, so a few tests are out of date and some rough edges are staying rough.

## How it was made

I designed the mode, directed it and tested it. AI tools wrote the code with me. The map is an AI recreation of Acid Lakes based on my own gameplay recordings. The brawler pictures are official artwork from Supercell's Fankit.

---

This material is unofficial and is not endorsed by Supercell. For more information see [Supercell's Fan Content Policy](https://www.supercell.com/fan-content-policy).

Made by [Tessa Kerk](https://www.tessa-kerk.com) · [LinkedIn](https://linkedin.com/in/tessa-kerk)
