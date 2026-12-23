# Contributing to DX5 Studio

Use Python 3.11 or newer on Linux. From the repository root, create a development environment without installing a desktop launcher.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt ruff==0.17.8
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest -v
.venv/bin/ruff check *.py tuning/*.py
.venv/bin/ruff format --check *.py tuning/*.py
```

Tests use simulated USB state, temporary libraries and generated image and measurement fixtures. Keep them independent of local files and network services. To test the GUI separately, unplug the DAC and use `XDG_DATA_HOME="$(mktemp -d)" ./run.sh`. A separate data directory alone does not isolate hardware.

## Where to make changes

- `studio.py` contains the Qt interface, worker dispatch and playback queue.
- `engine.py` handles APO parsing, response modeling and temporary playback. `storage.py` handles backup, verification and recovery for persistent writes.
- `tunings.py`, `tonality.py` and `tuning/fitter.py` handle targets, sound estimates and fitting.
- `community.py`, `squig.py` and `photos.py` implement online integrations.

Add regression tests for changed behavior. Keep live preview separate from persistent writes. Do not weaken destination checks, mute checks, backup or rollback. Describe any hardware tests separately from simulation.

Submit a focused pull request with reproduction steps. Only contribute material you have permission to share under GPL-3.0-only or a compatible license with documented attribution. Keep personal libraries, backups and product photos out of Git.

## Build the Linux AppImage

Use an x86-64 Ubuntu 22.04 build host with Python 3.12. Install the system packages listed in the [release workflow](.github/workflows/appimage.yml), then build from a clean checkout.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r appimage/requirements.txt
./appimage/build.sh v1.0.10
xvfb-run -a dist/DX5-Studio-v1.0.10-x86_64.AppImage --appimage-extract-and-run --self-test
```

The build checks the upstream runtime against a pinned SHA-256. When upgrading uruntime, verify the release digest and extraction policy before updating the pin. Test both normal launch and explicit extraction. The manual release workflow tests the source and the packaged application before creating a release from main.
