# Documentation illustrations

These explanatory illustrations were generated with the built-in image-generation tool, then reviewed for wheel arrangement, data flow, status labels and text. The reference photograph is [robot.jpg](robot.jpg), by the ROS2_VEX_IQ project author, 2026, licensed CC BY 4.0. The output illustrates the existing four ordinary omni wheels, one per chassis side; it is not a mechanical CAD reconstruction.

| File | Purpose |
| --- | --- |
| [experiment-workflow.png](experiment-workflow.png) | Commands, the prepared telemetry return, a journal and analysis between bounded trials |
| [apriltag-camera-setups.png](apriltag-camera-setups.png) | Two planned camera arrangements and their intended pose output |

The figures explicitly separate observed USB drive control, telemetry firmware that still needs hardware validation, and planned vision integration. Marker drawings are illustrative and must not be used as printable AprilTags. No chart or numerical accuracy claim represents a hardware measurement.

The illustrations are licensed CC BY 4.0; attribution and third-party boundaries are in [the media notices](../../THIRD_PARTY_NOTICES.md). Original generated PNG files are included without resampling.

## Generation prompts

<details>
<summary>Experiment workflow: initial prompt</summary>

```text
Create a polished educational infographic for the public ROS2_VEX_IQ GitHub documentation. Use case: scientific-educational. Landscape composition, generous white space, white background, dark navy sans-serif lettering, restrained teal, amber and violet accents. Crisp publication-quality technical illustration, readable at README width.

Image 1 is a hardware appearance reference only: preserve the distinctive white perforated square chassis, black Raspberry Pi case above it, and four ordinary omni wheels, ONE AT THE MIDDLE OF EACH SIDE, with adjacent wheel directions 90 degrees apart. These are NOT mecanum wheels and NOT four wheels at the corners. This is a schematic explanation, not a CAD reconstruction.

Title, verbatim: "Repeatable omni-drive experiments".
Build a clear left-to-right information diagram with clean orthogonal arrows and well-spaced illustrated cards. Cards: "Bounded plan", "Raspberry Pi", "VEX IQ Brain", "Omni chassis". Draw the robot beside the last card using the photo as appearance reference. The Brain can be a labeled controller card; do not invent detailed Brain geometry.
Plan goes to Pi. Pi sends a teal arrow to Brain labeled "USB motor commands". Brain drives the chassis with a short connection labeled "L / R / F / B".
A separate AMBER DASHED arrow returns from Brain to Pi, labeled "Encoders / RPM / gyro". Mark this return channel explicitly "Prepared firmware: bench validation pending".
Below the Pi, an amber log card labeled "Timestamped journal" leads to "Operator / AI analysis"; a subtle return arrow from analysis to plan means the NEXT experiment, not real-time motor corrections. Add small text beside analysis: "Between trials".
A VIOLET DOTTED camera input goes to the analysis card, labeled "AprilTag position + heading" and "Planned".
Small status legend: teal solid "USB drive observed"; amber dashed "Telemetry: not hardware validated"; violet dotted "Vision: planned".
Footer, verbatim: "Timing runs locally on the Pi. Camera tracking is not implemented yet."

Keep all requested words accurate and all arrows unambiguous. No charts, no invented measurement data, no numerical accuracy claims, no ROS logos, no credentials, no room photographs, no decorative sci-fi elements. Schematic camera and electronics icons are sufficient.
```

</details>

<details>
<summary>Experiment workflow: final targeted edit</summary>

```text
Edit this existing ROS2_VEX_IQ infographic with exactly two targeted corrections. Preserve its overall layout, typography, colors, robot photo illustration, all arrows, legend, status qualifications, footer and every other label.
1. Inside the card titled "VEX IQ Brain", replace ONLY the gamepad/controller-shaped icon with a simple schematic rectangular microcontroller enclosure icon featuring a small LCD screen and a few connector marks. It should read as an embedded robot Brain, not a handheld gamepad. Keep it flat, navy outline, consistent with the other icons. No detailed invented CAD geometry.
2. Inside the "Bounded plan" card, replace its small body text with exactly "A repeatable, bounded motor-command plan". Remove the square/line/turn examples; the current plan format specifies motor commands rather than high-level paths.
Make no other changes. All text must remain sharp and legible.
```

</details>

<details>
<summary>Camera comparison: prompt</summary>

```text
Create a matching, polished educational illustration for the public ROS2_VEX_IQ GitHub documentation. Use case: scientific-educational. A landscape image with two large side-by-side panels and a shared output strip. White background, dark navy readable sans-serif text, restrained teal and violet accents, subtle isometric room cutaways, crisp clean technical illustration. Use Image 1 ONLY as the reference for robot appearance, and Image 2 ONLY as the reference for diagram typography, line quality and color style.

Robot invariants in BOTH panels: a white perforated square chassis, black Raspberry Pi enclosure above it, FOUR ordinary omni wheels total, ONE AT THE MIDDLE OF EACH SIDE, adjacent wheel directions 90 degrees apart. Preserve the photographed robot's silhouette. Do NOT turn this into a mecanum or four-corner wheel chassis. These are explanatory hardware illustrations, not CAD or dimensionally exact reconstructions.

Title verbatim: "Two AprilTag measurement setups".
Small prominent violet status label verbatim: "Planned camera integration".

LEFT PANEL title verbatim: "Fixed camera overhead".
Show a camera firmly mounted above a bounded test area, looking DOWN at the robot. Show a translucent teal field-of-view cone aimed at one horizontal black-and-white square marker rigidly attached to the robot's upper platform. Make the camera and marker roles unmistakable. Labels verbatim: "Camera stays fixed", "One marker on robot", "Known marker height". No ceiling markers in this left panel.

RIGHT PANEL title verbatim: "Camera on robot".
Show the same robot with a small camera firmly mounted on its top, visibly looking UP. Above it, show a ceiling cutaway with multiple separate flat black-and-white square markers facing downward toward the camera; several markers lie within the upward translucent violet field-of-view cone. Labels verbatim: "Upward-facing camera", "Mapped ceiling markers", "Known camera mounting". No fixed external camera in this right panel.

Under BOTH panels, arrows converge into one shared strip labeled verbatim: "Body position x, y + heading + capture time".
Add one short shared requirement line verbatim: "Calibrated optics and measured geometry".
Footer verbatim: "Concept only: camera tracking is not implemented. Markers are illustrative."

Use enough whitespace for every label. Correct arrow directions and distinct camera positions are essential. No accuracy numbers, no synthetic plots, no performance claims, no personal room details, no people, no QR-style clutter, no extra wheels, no brand slogans.
```

</details>
