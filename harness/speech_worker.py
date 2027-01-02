"""Speaks. Runs as its own process, so that its memory is free again when nobody talks. Nothing is written to disk.
In: one line of JSON for each text {"text", "voice", "speed"}. Out: four bytes with the length, then a WAV file of that length (0 = it did not work)."""
import array
import json
import os
import struct
import sys
from pathlib import Path


def main(engine, folder, light, threads):
    out = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)                                                # what the engine prints must not get between the sounds
    engine, folder, light = Path(engine), Path(folder), Path(light)
    for place in {f.parent for f in engine.rglob("*.dll")}:
        os.add_dll_directory(str(place))
    sys.path.insert(0, str(engine))
    import sherpa_onnx as s
    onnx = folder / "model.onnx"
    if folder.is_dir():
        os.chdir(folder)                                         # FOUND: one part of the voice cannot open a path with ö or И in it, so it gets none
    supertonic = s.OfflineTtsSupertonicModelConfig(**{part: str(light / f"{part}.int8.onnx") for part in ("duration_predictor", "text_encoder", "vector_estimator", "vocoder")},
                                                   tts_json=str(light / "tts.json"), unicode_indexer=str(light / "unicode_indexer.bin"), voice_style=str(light / "voice.bin"))
    kokoro = s.OfflineTtsKokoroModelConfig(model=str(onnx), voices=str(folder / "voices.bin"), tokens=str(folder / "tokens.txt"), data_dir="espeak-ng-data",
                                           lexicon=f"{folder / 'lexicon-us-en.txt'}")
    british = s.OfflineTtsKokoroModelConfig(model=str(onnx), voices=str(folder / "voices.bin"), tokens=str(folder / "tokens.txt"), data_dir="espeak-ng-data",
                                            lexicon=f"{folder / 'lexicon-gb-en.txt'}")
    made = {}

    def speaker(voice):
        kind = "light" if voice >= 100 else "gb" if 20 <= voice <= 27 else "us"
        if kind not in made:
            made.clear()                                         # only one at a time: each takes some hundred MB
            made[kind] = s.OfflineTts(s.OfflineTtsConfig(model=s.OfflineTtsModelConfig(**{"light": {"supertonic": supertonic, "num_threads": 2}, "gb": {"kokoro": british, "num_threads": int(threads)}, "us": {"kokoro": kokoro, "num_threads": int(threads)}}[kind], provider="cpu"), max_num_sentences=1))
        return made[kind]
    for line in sys.stdin.buffer:
        try:
            ask = json.loads(line)
            model = speaker(ask["voice"])
            if not ask["text"]:
                raise ValueError("only loaded")
            if ask["voice"] >= 100:
                how = s.GenerationConfig()
                how.sid, how.speed, how.num_steps = ask["voice"] - 100, ask["speed"], 8          # 5 is usual, 8 sounds cleaner
                sound = model.generate(ask["text"], how)
            else:
                sound = model.generate(ask["text"], sid=ask["voice"], speed=ask["speed"])
            data = array.array("h", (int(max(-1.0, min(1.0, x)) * 32767) for x in sound.samples)).tobytes()
            data = b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, sound.sample_rate, sound.sample_rate * 2, 2, 16) + b"data" + struct.pack("<I", len(data)) + data
        except Exception as error:                               # noqa: BLE001  one bad text must not end the voice
            print("speech:", repr(error)[:300], file=sys.stderr)
            data = b""
        out.write(struct.pack("<I", len(data)) + data)
        out.flush()


if __name__ == "__main__":
    main(*sys.argv[1:5])
