# ROS 2 / Nav2 provenance costmap layer (Phase 2)

Planned: a `nav2_costmap_2d` layer plugin that stores, per cell, the surface class and provenance
(`measured` / `verified` / `imagined`) and inflates cost only where provenance is `imagined`.
