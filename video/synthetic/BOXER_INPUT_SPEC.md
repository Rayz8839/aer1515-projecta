# Synthetic sequence → Boxer: input spec

From a read-only code inspection on 2026-12-04. L = `boxer/loaders/ca_loader.py`.

## Layout: `boxer/sample_data/ca1m-syn-<x>/`
- The folder name must start with `ca1m` (`run_boxer.py:149`). The data dir is found by globbing `**/world.gt/instances.json`, so a flat layout is fine.
- Tags are integer ns timestamps of equal width; they are sorted as strings (L:113). Frame index 0 is skipped (`--start_n 1` is the default in both Boxer and eval_map).
- Per frame:
  - `<tag>.wide/image.png`: RGB. Real data is 1024×768; use the same.
  - `<tag>.wide/image/K.json`: `[[fx,0,cx],[0,fy,cy],[0,0,1]]`, pixels, pinhole, no distortion. Real: fx=fy=853.65.
  - `<tag>.wide/depth.png`: uint16 mm, 0 = invalid, **z-depth**. Any resolution; it is nearest-resized to RGB, and the RGB K is used. Real is 256×192.
  - `<tag>.wide/instances.json`: list of `{"id": "<str>"}`, the GT objects visible in this frame. **We compute this ourselves** (projection + occlusion). Used by `--gt2d` and by eval.
  - `<tag>.gt/RT.json`: 4×4 **camera-to-world**, row-major, metres, **OpenCV camera axes**. From Blender: `R_cv = R_bl @ diag(1,-1,-1)`.
- `world.gt/instances.json`: list of `{id, category, position[3] (centre), scale[3] (full extents), R (3×3 object→world)}`. Use **yaw-only** boxes. Filters: category floor/wall/shelter dropped; boxes with a side over 3 m dropped; sides under 5 cm grown to 5 cm.
- Gravity is hard-coded as world −Z. A Blender Z-up world needs no conversion.

## Depth override
`BOXER_DEPTH_DIR=/abs/root` → `/abs/root/<seq>/<tag>.png`. A depth file is always opened, even with `--no_sdp`.
`da3_depth.py --seqs <seq> --poses ...` reads the same folder and needs `<tag>.wide/depth.png` to exist (it computes error stats against it).

## 2D boxes
- `--gt2d`: computed on the fly by projecting the visible GT boxes; prob 0.5.
- Detector: `<out>/<seq>/owl_2dbbs.csv` with `--cache2d`. Header: `time_ns,frame_id,sensor,device,img_width,img_height,x1,y1,x2,y2,name,instance,sem_id,prob`. Coordinates are in the image **stretched to 960×960**, and `time_ns` = tag (matched within ±50 ms).

## Commands (repo root)
```
cd boxer && BOXER_DEPTH_DIR=/abs/depth ../.venv/bin/python run_boxer.py --input ca1m-syn-001 --skip_viz --fuse --gt2d   --output_dir /abs/out
cd boxer && BOXER_DEPTH_DIR=/abs/depth ../.venv/bin/python run_boxer.py --input ca1m-syn-001 --skip_viz --fuse --cache2d --output_dir /abs/out
.venv/bin/python ca1m_eval/refuse_nms.py /abs/out          # check that it accepts a custom seq
.venv/bin/python ca1m_eval/eval_map.py --pred_dir /abs/out --seqs ca1m-syn-001 --json /abs/out/metrics.json
```

## Output `boxer_3dbbs.csv` (also `_fused`, `_fused_nms`)
`time_ns,tx,ty,tz,qw,qx,qy,qz,scale_x,scale_y,scale_z,name,instance,sem_id,prob` (columns `*_world_object`), in the world frame. Scales are full extents. In Blender: a cube with `scale = s/2` and `rotation = Quaternion((qw,qx,qy,qz))`.

## To verify
Round-trip a GT box through the loader and CSV before trusting the rotation convention. Only the 4:3 aspect has been seen. refuse_nms.py may hard-code the 10 seqs.
