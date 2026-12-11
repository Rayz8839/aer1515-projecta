# Camera-Only Metric 3D Object Boxes (AER1515)

We reproduce [Boxer](https://github.com/facebookresearch/boxer)'s CA-1M results (its evaluation code
is unreleased, so we reimplemented it), then replace the iPad LiDAR with what a phone or robot without a
depth sensor has: a camera and an IMU (poses + gravity). We test predicted depth (Depth Anything 3, MoGe),
other 2D detectors (YOLO-World, YOLOE, OWLv2-L), a lower detector cutoff, and a multi-view box refinement.

**Full explanation of every result, figure and command: [`RESULTS_GUIDE.md`](RESULTS_GUIDE.md).**

## Layout

| path | contents |
|------|----------|
| `ca1m_eval/` | our code: data download, scoring, depth sources, 2D detectors, refinement, figures. File list in `RESULTS_GUIDE.md`; scoring protocol in [`ca1m_eval/README.md`](ca1m_eval/README.md). |
| `boxer/` | Boxer, git submodule (unmodified upstream + `patches/boxer_ca_loader.patch`) |
| `third_party/depth-anything-3/` | Depth Anything 3, git submodule |
| `patches/` | our changes to upstream code (Boxer: optional `BOXER_DEPTH_DIR` depth override) |
| `results/` | **sample only**: metrics for every config, one sequence (`ca1m-val-42897552`) of raw outputs, `report/tables.txt`, `report/final/` figures, paper source |

## Setup

```bash
git clone --recurse-submodules <this repo> && cd <repo>
git -C boxer apply ../patches/boxer_ca_loader.patch

# Boxer env
uv venv .venv --python 3.12 && source .venv/bin/activate
uv pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128
uv pip install numpy opencv-python tqdm dill pillow scipy matplotlib
(cd boxer && bash scripts/download_ckpts.sh)
deactivate

# Depth Anything 3 env (separate, conflicting deps)
uv venv .venv-da3 --python 3.12 && source .venv-da3/bin/activate
uv pip install -e third_party/depth-anything-3
deactivate

# MoGe env and 2D-detector env (only for those experiments)
uv venv .venv-moge --python 3.12 && .venv-moge/bin/pip install torch "git+https://github.com/microsoft/MoGe.git"
uv venv .venv-det  --python 3.12 && .venv-det/bin/pip install torch transformers ultralytics "git+https://github.com/ultralytics/CLIP.git"
```

## Reproduce (short version; every step is explained in RESULTS_GUIDE.md)

```bash
.venv/bin/python ca1m_eval/download_ca1m_eval.py --accept-license   # 10 CA-1M val videos, ~5 GB
bash ca1m_eval/run_baselines.sh                                     # Boxer: owl_rgbd owl_rgb gt2d_rgbd gt2d_rgb
.venv-da3/bin/python ca1m_eval/da3_depth.py --model depth-anything/DA3NESTED-GIANT-LARGE-1.1 --name da3nested --chunk 16 --poses
bash ca1m_eval/run_baselines.sh owl_da3nested                       # Boxer with predicted depth
bash ca1m_eval/run_detectors.sh                                     # other 2D detectors
bash ca1m_eval/run_refine_all.sh                                    # multi-view refinement (optional step)
.venv/bin/python ca1m_eval/make_tables.py && .venv/bin/python ca1m_eval/make_final_figs.py
```

## Main results (CA-1M val, 10 videos, per-frame mAP over 3D IoU 0.05–0.5)

| setup | 2D boxes | depth | per-frame | per-scene |
|---|---|---|---|---|
| Boxer, paper setup | OWLv2 | iPad LiDAR | 0.216 | 0.288 |
| Boxer, no depth | OWLv2 | none | 0.100 | 0.095 |
| **ours, camera + IMU** | YOLOE-11L | DA3-Nested, 16 frames + CA-1M poses | **0.188** | 0.175 |
| upper bound | true 2D boxes | iPad LiDAR | 0.450 | 0.404 |

Our camera + IMU setup closes 76% of the gap between no depth and LiDAR. The multi-view refinement does
not beat Boxer's averaging. All tables: `results/report/tables.txt`.
