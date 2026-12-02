# nate-phonogen

TODO: description

## Installation

```sh
uv sync
```

## Usage

Generate codenames from the built-in word parts or pass a UTF-8 text file to
learn parts from its vocabulary. `phono` prints a JSON array of names with
two-space indentation.

```sh
uv run nate-phonogen phono
uv run nate-phonogen phono caesar-latin.txt
```

`phono` uses Latin-script vowel groups to split words into syllable-like
fragments. It favors fragments that occur in several distinct words and
recombines beginnings, middles, and endings into new names. A short or
repetitive text may yield fewer than 20 names.

To reuse the learned parts across runs, save them with `extract` and pass the
JSON file to `phono` with `--parts`.

```sh
uv run nate-phonogen extract caesar-latin.txt caesar-parts.json
uv run nate-phonogen phono --parts caesar-parts.json
```

The JSON stores the weighted beginnings, middles, and endings, plus the source
vocabulary that `phono` uses to avoid returning words from the original text.

Pass a UTF-8 text file as the positional argument to `ortho`. The result goes to
standard output by default. Use `-o` to write it to a file.

```sh
uv run nate-phonogen ortho input.txt
uv run nate-phonogen ortho input.txt -o output.txt
```

To also allow letter pairs from the saved vocabulary when rewriting, pass the
same file to `ortho`.

```sh
uv run nate-phonogen ortho input.txt --parts caesar-parts.json
```

## License

MIT / Expat
