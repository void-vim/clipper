{ pkgs ? import <nixpkgs> {} }:

pkgs.mkShell {
  buildInputs = with pkgs; [
    python3
    ollama
    ffmpeg
    zlib
    libsndfile
  ];

  shellHook = ''
    export LD_LIBRARY_PATH="${pkgs.stdenv.cc.cc.lib}/lib:${pkgs.zlib}/lib:${pkgs.libsndfile}/lib:$LD_LIBRARY_PATH"

    if [ ! -d .venv ]; then
      echo "[INFO] Creating Python virtual environment..."
      python -m venv .venv
      echo "[INFO] Installing faster-whisper..."
      .venv/bin/pip install --upgrade pip
      .venv/bin/pip install faster-whisper
    fi
    source .venv/bin/activate

    if ! ollama list 2>/dev/null | grep -q "llama3.1:8b"; then
      echo "[INFO] Pulling Ollama model llama3.1:8b..."
      ollama pull llama3.1:8b
    fi

    echo "[INFO] Pre-downloading Whisper medium model..."
    .venv/bin/python - <<'PY'
from faster_whisper import WhisperModel
WhisperModel("medium", device="cpu", compute_type="int8")
print("[INFO] Whisper medium model ready.")
PY

    echo "[INFO] run: python -m clipper <input_video> <background_video>"
  '';
}
