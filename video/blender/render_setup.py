"""Headless per-section render settings (called by video/render_sections.sh before -a).
Sets resolution %, PNG frame output, --engine CYCLES|EEVEE [--samples N], frame range from the scene, and a lighter EEVEE sample count for prototypes."""
import bpy, sys
argv = sys.argv[sys.argv.index("--") + 1:]
pct = int(argv[argv.index("--pct") + 1]) if "--pct" in argv else 50
out = argv[argv.index("--out") + 1]
sc = bpy.context.scene
r = sc.render
r.resolution_percentage = pct
r.image_settings.file_format = "PNG"
r.image_settings.color_mode = "RGB"
r.filepath = out + "\\"   # PNG frames into a folder per scene
r.use_file_extension = True
step = int(argv[argv.index("--step") + 1]) if "--step" in argv else 1
if step > 1:
    sc.frame_step = step
eng = argv[argv.index("--engine") + 1].upper() if "--engine" in argv else "EEVEE"
if eng == "CYCLES":
    # prototype look: path traced, GPU, low samples + denoise; final renders stay EEVEE + full textures
    pr = bpy.context.preferences.addons["cycles"].preferences
    for dt in ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"):
        try:
            pr.compute_device_type = dt; pr.get_devices()
            gpus = [d for d in pr.devices if d.type == dt]
            if gpus:
                for d in pr.devices: d.use = d.type == dt
                break
        except Exception:
            continue
    sc.render.engine = "CYCLES"
    cy = sc.cycles
    cy.device = "GPU" if pr.compute_device_type != "NONE" else "CPU"
    samples = int(argv[argv.index("--samples") + 1]) if "--samples" in argv else 48
    cy.samples = samples; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.03
    cy.use_denoising = True
    try: cy.denoiser = "OPTIX" if pr.compute_device_type == "OPTIX" else "OPENIMAGEDENOISE"
    except Exception: pass
    cy.max_bounces = 6; cy.diffuse_bounces = 3; cy.glossy_bounces = 3; cy.transmission_bounces = 6; cy.transparent_max_bounces = 16
    cy.caustics_reflective = False; cy.caustics_refractive = False
    cy.sample_clamp_indirect = 8.0
    sc.render.use_persistent_data = True
    sc.render.use_overwrite = False   # resume: frames already on disk are skipped
    try: sc.render.compositor_device = "GPU"      # frost blur + glare at 1080p are slow on the CPU
    except Exception as e: print("compositor_device:", e)
    sc.render.image_settings.compression = 0      # PNG save time (frames are re-encoded anyway)
    print("render_setup: CYCLES", cy.device, pr.compute_device_type, samples, "spp")
elif pct < 100:
    try:
        sc.eevee.taa_render_samples = min(sc.eevee.taa_render_samples, 32)
    except Exception:
        pass
print(f"render_setup: {sc.name} {r.resolution_x}x{r.resolution_y}@{pct}% frames {sc.frame_start}-{sc.frame_end} -> {out}")
