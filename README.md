# ufast kits

`eng-1.00` + `eng-1.01`, joined in this order, are one squashfs image (98,979,840 bytes, SHA-256 `7db74e7eef0391542b299715ba76bf9654eefe8ef146183755b88e59b6c8ccc0`). ufast downloads it once, checks the fingerprint and mounts it read-only.

It holds unmodified open-source programs:

| Program | Licence | Source |
|---|---|---|
| FFmpeg 8.0.1 with x264 and other libraries, from Ubuntu 26.04 | GPL 2+ | https://launchpad.net/ubuntu/+source/ffmpeg |
| llama.cpp (`llama.cpp-tools`, ggml), from Ubuntu 26.04 | MIT | https://launchpad.net/ubuntu/+source/llama.cpp |
| ONNX Runtime for Python, from Ubuntu 26.04 | MIT | https://launchpad.net/ubuntu/+source/onnxruntime |
| piper-tts 1.9.2 with espeak-ng data | GPL 3 | https://pypi.org/project/piper-tts/1.9.2/ |

Source packages of the exact Ubuntu versions are available from the links above. No model or voice is stored here; those are downloaded from their makers.
