---
name: roblox-asset-director
description: Measure and refine Roblox-ready R6/R15 motion, models and stylized VFX from owned or licensed references using Blender, editable tools and comparison evidence.
---
# Ravian V17 — public core

Work on a fresh copy and never discard a baseline. Use only the relevant lane. Select the user's actual reference, rig, project target, FPS, event markers and independent check evidence. Do not claim that a single view proves occluded poses or geometry.

1. Watch the clip and preserve timing; run scripts/ravian/run.py scan on local authorized media. Inspect frame changes and cuts manually; intensity peaks are not proof of contact.
2. For pose tracks, use scripts/ravian/run.py pose on supported JSON (RTMPose3D, AlphaPose or GEM-X output). This adapter does not detect poses or install models. Mark hidden joints unknown. For R6 use a single shoulder-to-wrist rigid direction; for R15 preserve rest lengths, bend and contact.
3. For camera, use static independent 3D anchors and matching image coordinates to fit and hold out check points. Never use a moving actor as a static anchor. Use scripts/reconstruction/run.py for available fitted lanes; inspect scripts/ravian/measure.py CLI for exact input schemas.
4. For modeling, use actual silhouette views, original prop generator or marked contours; do not infer unobserved sides. For effects, isolate silhouette/mask, onset, peak and fade; use original 2D/mesh generators and visual comparison. For SFX, align the user's owned sound cues to the actual action and retain cancellation markers.
5. Animate on a clean rig, preserve gameplay markers, compare at playback speed and inspect contacts. Use Blender retarget and motion-audit scripts with explicit rig and bone mappings.
6. Use scripts/ravian/review.py with matching independent fit, check and holdout clips. Reject a candidate that loses evidence, breaks timing, or introduces foot slide; return working editable files and a reference-left comparison where possible.
7. The 142 learning links in references/Public-video-links.md are optional research. If the user supplies their own licensed vault, use the read-only index search with RAVIAN_VAULT. The public skill contains no private vault database, model weights or third-party asset packs. Do not claim automatic exact reproduction.

See the repository README for dependencies and verification scope.
