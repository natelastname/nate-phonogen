import json
import subprocess
import sys

from nate_phonogen.phono import CorpusParts


def test_extract_saves_parts_that_phono_and_ortho_can_reuse(tmp_path):
    text = (
        "Bellatores amaverunt arcam. Veterani vocaverunt legatos. "
        "Matrona ambulavit ad porticum et coronam patriae tulit."
    )
    source = tmp_path / "source text.txt"
    source.write_text(text, encoding="utf-8")
    parts_file = tmp_path / "word parts.json"

    def run(*args):
        return subprocess.run(
            [sys.executable, "-c", "from nate_phonogen.cli import cli; cli()", *args],
            cwd=tmp_path,
            check=True,
            capture_output=True,
            text=True,
            timeout=10,
        )

    run("extract", source.name, parts_file.name)
    source.unlink()
    loaded = CorpusParts.from_json(parts_file.read_text(encoding="utf-8"))

    result = run("phono", "--parts", parts_file.name)
    names = json.loads(result.stdout)
    assert names
    assert result.stdout == json.dumps(names, ensure_ascii=False, indent=2) + "\n"
    assert loaded.words.isdisjoint(name.casefold() for name in names)

    input_file = tmp_path / "target.txt"
    input_file.write_text("zz", encoding="utf-8")
    assert run("ortho", input_file.name).stdout == ""
    out = tmp_path / "output.txt"
    run("ortho", input_file.name, "--parts", parts_file.name, "-o", out.name)
    result = out.read_text(encoding="utf-8").casefold()
    pairs = {
        left + right for word in loaded.words for left, right in zip(word, word[1:])
    }
    assert result in pairs and result != "zz"
