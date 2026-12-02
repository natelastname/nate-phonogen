# nate-phonogen

TODO: description

## Installation

```sh
uv sync
```

## Usage

Generate codenames with `phono`.

```sh
uv run nate-phonogen phono
```

Pass a UTF-8 text file as the positional argument to `ortho`. The result goes to
standard output by default. Use `-o` to write it to a file.

```sh
uv run nate-phonogen ortho input.txt
uv run nate-phonogen ortho input.txt -o output.txt
```

## License

MIT / Expat
