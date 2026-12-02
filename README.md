# nate-phonogen

TODO: description

## Installation

```sh
uv sync
```

## Usage

Generate codenames from the built-in word parts or pass a UTF-8 text file to
learn parts from its vocabulary.

```sh
uv run nate-phonogen phono
uv run nate-phonogen phono caesar-latin.txt
```

`phono` uses Latin-script vowel groups to split words into syllable-like
fragments. It favors fragments that occur in several distinct words and
recombines beginnings, middles, and endings into new names. A short or
repetitive text may yield fewer than 20 names.

Pass a UTF-8 text file as the positional argument to `ortho`. The result goes to
standard output by default. Use `-o` to write it to a file.

```sh
uv run nate-phonogen ortho input.txt
uv run nate-phonogen ortho input.txt -o output.txt
```

## License

MIT / Expat
