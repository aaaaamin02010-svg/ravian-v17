![Ravian project banner](media/banner.svg)

# Ravian V17 — Roblox Asset Director ⚡

**Match the move. Keep the keyframes.**

Free, editable reference reconstruction and animation engineering tools for Roblox and Blender.

Stop guessing why an animation doesn't look like your reference. Ravian helps you break a clip into frames, recover visible movement evidence, solve cameras, fit geometry and effects, and reject a candidate when it makes the result worse. Built for R6/R15, Blender and Roblox Studio workflows.

- Frame scanning, pose-track adapters, camera calibration and optical-flow tracking.
- Bounded camera, rig, geometry and VFX parameter fitting against withheld evidence.
- Foot-plant, timing and trajectory regression gates.
- Original Blender motion, model and VFX generators, retargeting and flipbook tools.
- 142 external video learning references.
- Companion **[Ravian Vault](https://github.com/aaaaamin02010-svg/ravian-vault)**: 1,000 editable R6 Actions and 1,000 VFX presets (separate repository/package).

This is the **public core of V17**, not a redistributable copy of the private production vault. It aims for close reference reconstruction, not guaranteed automatic 1:1 results. Detector adapters consume measurements; no models, weights, paid packs, private clips or external asset binaries are bundled.

## See the workflow in action

![Sample of the companion vault R6 animation reel](media/motion-preview.gif)

Actual Blender reference-motion samples; not a before/after reconstruction benchmark.

## Try it
Copy `roblox-asset-director/` into your project's `.agents/skills/` directory. Use an AI coding assistant with the skill enabled, upload your own licensed reference and say:

> Use $roblox-asset-director. Match the reference as closely as possible on a new editable copy. Measure the timing, silhouette, contacts and camera. Keep original files and gameplay intact. Return a side-by-side comparison and report any remaining visible differences.

Run commands from the skill folder. Install dependencies in an isolated Python environment:
```sh
python -m pip install -r requirements.txt
python scripts/ravian/run.py scan clip.mp4 scan.json
python scripts/ravian/run.py pose Examples/actor.json observations.json
python scripts/reconstruction/benchmark.py synthetic-results.json
python scripts/ravian/review.py Examples/plan.json Examples/before.json Examples/after.json
```

The synthetic benchmarks test known geometry, cameras, rig motion and effects against independent generated observations; they do not demonstrate a perfect recreation of unseen real footage. The slipped-foot fixture is rejected correctly. Blender generators are starting points, not a guarantee of production quality. Actual Roblox Studio playback, hardware performance and detector model installation are separate checks.

Own or license your input references. Preserve the creators' credits; use the external links for learning, not republication. Enjoy the free release and build something great.

## Contributing

Pick a real animation mismatch or test case. Include the expected motion, actual result, a minimal reproduction and your Blender/Python versions. Share only files you have rights to distribute. See [CONTRIBUTING.md](CONTRIBUTING.md) and [VERIFICATION.md](VERIFICATION.md).
