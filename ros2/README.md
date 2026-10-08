# ROS 2 drivers and Nav2 provenance costmap layer (Phase 2)

One driver per platform profile in `interventional_perception/platforms.py` implements the
experiments that profile lists (e.g. `turtlebot4_driver`, `realsense_driver`).

Planned: a `nav2_costmap_2d` layer plugin that stores, per cell, the surface class and provenance
(`measured` / `verified` / `imagined`) and inflates cost only where provenance is `imagined`.
