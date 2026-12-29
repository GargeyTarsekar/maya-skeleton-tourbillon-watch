<div align="center">

# Luxury Mechanical Skeleton Tourbillon Watch

*High-detail mechanical skeleton tourbillon wristwatch — including bracelet and twin-pusher chronograph leather strap variants — built procedurally in Autodesk Maya 2024 and rendered with Arnold via an MCP-assisted AI workflow.*

<img src="renders/chrono/chrono_hero_3q_beauty.png" width="48%" alt="Chronograph Leather Strap Tourbillon Hero"> <img src="renders/complete/complete_hero_3q_beauty.png" width="48%" alt="3-Link Bracelet Tourbillon Hero">

![Autodesk Maya 2024](https://img.shields.io/badge/Autodesk%20Maya-2024-0696D7?logo=autodesk&logoColor=white)
![Arnold](https://img.shields.io/badge/Renderer-Arnold-222222)
![Workflow](https://img.shields.io/badge/Workflow-Maya%20MCP-6E40C9)
![Python](https://img.shields.io/badge/Scripts-Python%203-3776AB?logo=python&logoColor=white)

</div>

---

## Overview

This repository contains the modular Maya 2024 Python build scripts, progressive `.ma` scene checkpoints, and 28 paired Arnold beauty & wireframe renders for a **Luxury Mechanical Skeleton Tourbillon Watch**. Built through an **AI-driven Model Context Protocol (MCP) server** connected to **Autodesk Maya 2024**, the workflow progresses cleanly from raw modeling to macro lookdev, full articulated bracelet, and chronograph leather-strap variants:

1. **Base Model & Shaders (`build_tourbillon_watch.py`)** — skeletonized bridges, gear train, tourbillon cage, bezel, dial markers, hands & crown
2. **Macro Lookdev (`lookdev_tourbillon_watch.py`)** — UV-free procedural PBR Arnold shaders and studio lighting rig
3. **Articulated Bracelet Edition (`complete_tourbillon_watch.py`)** — 3-link brushed/polished metal bracelet, folding clasp & exhibition sapphire caseback
4. **Chronograph Leather Edition (`complete_chrono_leather_watch.py`)** — twin chronograph pushers, padded stitched leather strap, folding deployment clasp & exhibition caseback

---

## Render Showcase

### Chronograph Stitched Leather Edition (`chrono/`)
| Hero 3/4 | Top Dial | Macro Tourbillon | Caseback 3/4 |
| :---: | :---: | :---: | :---: |
| ![Chrono Hero](renders/chrono/chrono_hero_3q_beauty.png) | ![Chrono Dial](renders/chrono/chrono_top_dial_beauty.png) | ![Chrono Macro](renders/chrono/chrono_macro_tourbillon_beauty.png) | ![Chrono Caseback](renders/chrono/chrono_caseback_3q_beauty.png) |

### Articulated 3-Link Bracelet Edition (`complete/`)
| Hero 3/4 | Side Crown | Macro Tourbillon | Caseback 3/4 |
| :---: | :---: | :---: | :---: |
| ![Complete Hero](renders/complete/complete_hero_3q_beauty.png) | ![Complete Side](renders/complete/complete_side_crown_beauty.png) | ![Complete Macro](renders/complete/complete_macro_tourbillon_beauty.png) | ![Complete Caseback](renders/complete/complete_caseback_3q_beauty.png) |

<details>
<summary><b>View wireframe topology & base lookdev renders (<code>base/</code>)</b></summary>

| Base Hero Beauty | Base Hero Wireframe | Chrono Dial Wireframe | Bracelet Hero Wireframe |
| :---: | :---: | :---: | :---: |
| ![Base Hero](renders/base/watch_hero_3q_beauty.png) | ![Base Wire](renders/base/watch_hero_3q_wireframe.png) | ![Chrono Wire](renders/chrono/chrono_top_dial_wireframe.png) | ![Complete Wire](renders/complete/complete_hero_3q_wireframe.png) |

</details>

---

## Repository Structure

```text
maya-skeleton-tourbillon-watch/
├── renders/
│   ├── base/                                   # Lookdev beauty & wireframe pairs (8 PNGs)
│   ├── complete/                               # 3-link bracelet beauty & wireframe (10 PNGs)
│   └── chrono/                                 # Chronograph leather beauty & wireframe (10 PNGs)
├── scenes/
│   ├── SkeletonWatch_Tourbillon_ModelAndTex.ma # Stage 1: geometry & base shaders
│   ├── SkeletonWatch_Tourbillon_Lookdev_FINAL.ma # Stage 2: lookdev shaders & studio rig
│   └── SkeletonWatch_Tourbillon_COMPLETE.ma    # Stage 3: completed strap/bracelet build
├── scripts/
│   ├── build_tourbillon_watch.py               # Stage 1: procedural watch geometry & shaders
│   ├── lookdev_tourbillon_watch.py             # Stage 2: UV-free PBR lookdev & lighting
│   ├── complete_tourbillon_watch.py            # Stage 3a: 3-link bracelet & exhibition back
│   └── complete_chrono_leather_watch.py        # Stage 3b: chrono pushers & stitched strap
├── .gitignore
└── README.md
```

---

## Pipeline & Usage

Open any checkpoint inside `scenes/` in **Autodesk Maya 2024** with the **Arnold (mtoa)** plugin loaded, or run the Python scripts in sequence via Maya's Script Editor / `mayapy` / Maya MCP server:
1. `scripts/build_tourbillon_watch.py` → saves `scenes/SkeletonWatch_Tourbillon_ModelAndTex.ma`
2. `scripts/lookdev_tourbillon_watch.py` → saves `scenes/SkeletonWatch_Tourbillon_Lookdev_FINAL.ma` and renders `renders/base/`
3. `scripts/complete_tourbillon_watch.py` → renders `renders/complete/` (3-link bracelet edition)
4. `scripts/complete_chrono_leather_watch.py` → renders `renders/chrono/` (chronograph leather edition)

> **Note:** Both completion scripts save to `scenes/SkeletonWatch_Tourbillon_COMPLETE.ma`; the currently checked-in file represents the final executed pass. External reference images used during MCP sessions are not bundled in this repository.
