{pkgs ? import <nixpkgs> {}}:
pkgs.mkShell {
  buildInputs = with pkgs; [
    python3
    uv
    ffmpeg
    zlib
    libsndfile
  ];

  shellHook = ''
    export LD_LIBRARY_PATH="${pkgs.stdenv.cc.cc.lib}/lib:${pkgs.zlib}/lib:${pkgs.libsndfile}/lib:$LD_LIBRARY_PATH"

    if [ ! -d .venv ]; then
      echo "[INFO] Creating Python virtual environment..."
      uv venv .venv
      echo "[INFO] Installing dependencies..."
      uv pip install --python .venv/bin/python \
        "av<19" \
        faster-whisper \
        google-api-python-client \
        google-auth-oauthlib \
        requests \
        python-dotenv \
        opencv-python
    fi

    source .venv/bin/activate

    echo "[INFO] Pre-downloading Whisper small model..."
    .venv/bin/python - <<'PY'
from faster_whisper import WhisperModel
WhisperModel("small", device="cpu", compute_type="int8")
print("[INFO] Whisper Small model ready.")
PY

    echo "[INFO] run: python -m clipper"
  '';
}
