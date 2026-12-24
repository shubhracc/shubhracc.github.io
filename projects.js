/*
  PROJECTS
  --------
  Every project on the site comes from this list. The admin page ("Edit" and
  "New project" tabs) and the CAD pipeline rewrite this file, so edit it there,
  or by hand if you keep it valid JSON inside "window.PROJECTS = [ ... ];".

  id        short name used in the link, e.g. #/rocketry-payload
  title     shown on the card and the project page
  when      free text, e.g. "Summer 2026"
  where     who it was for (company, team, course)
  tags      a few tools or skills
  summary   one or two sentences for the card
  body      paragraphs for the project page
  cover     picture for the card. Projects without one go in the plain list
            under "Other things I've worked on".
  tint      the colour of the project's section on the home page and its
            page, as a light hex colour like "#b9cdf0" (dark mode is worked
            out from it). Leave it out for a default.
  coverOrbit  the camera angle used when the card picture is re-rendered
  recolor   false = keep the model's own colours instead of CAD_COLORS
  media     what the project page shows, in order:
    { "type": "model",   "src": "assets/models/x.glb", "caption": "...", "orbit": "35deg 70deg auto" }
    { "type": "image",   "src": "...", "caption": "..." }
    { "type": "drawing", "pages": ["...-1.png"], "pdf": "....pdf", "caption": "..." }
    { "type": "pdf",     "src": "....pdf", "caption": "..." }   shown in a viewer
    { "type": "video",   "src": "....mp4", "caption": "...", "loop": true }   loop: plays silently on repeat, no controls
    { "type": "file",    "src": "....zip", "caption": "..." }   download link
    { "type": "code",    "src": "....py",  "caption": "..." }   coloured code viewer
*/
window.PROJECTS = [
  {
    "id": "drone-frame",
    "title": "Drone frame vibration study",
    "when": "December 2026",
    "where": "Personal project",
    "tags": [
      "Python",
      "OpenCV",
      "Onshape",
      "Ansys Mechanical",
      "Matplotlib"
    ],
    "summary": "I traced my 5 inch FPV drone frame into CAD from phone photos with a Python photo-to-CAD script I built with Claude, predicted its vibration modes in Ansys, then checked the predictions against gyro data from the maiden flight.",
    "body": [
      "I'm building a 5 inch FPV quad on a Mark4-style carbon frame. Before flying it I wanted to know if the motors would shake the frame at one of its natural frequencies, because that vibration ends up in the flight controller's gyro, where it makes motors run hot and the quad twitch.",
      "There was no CAD for the frame, so I built it from photos with photo2cad.py, a Python script I built with Claude, Anthropic's AI assistant, for this project. You lay the flat carbon parts on white paper next to a printed checkerboard and take one photo from above. The script finds the board’s corners, flattens the photo to true scale, corrects for the parts’ thickness, traces every outline and hole, and rebuilds each part as a clean STEP solid from lines and arcs. The 30.5 mm flight controller holes came out between 30.3 and 30.7 mm, and I checked the arms with calipers.",
      "I put the parts together in Onshape and ran a free-free modal analysis in Ansys Mechanical: carbon fibre plates and arms, aluminium standoffs, bonded joints, and point masses for the four motors (34 g each), the battery (180 g) and the flight controller stack (20 g). Each step of added mass pulled the modes down a lot. The first mode, the arms flapping, went from 177 Hz on the bare frame to 74 Hz fully loaded.",
      "To see which modes matter, I took bench data for the same motor (Emax RS2205 2300KV, from Mini Quad Test Bench) and drew a Campbell diagram. A spinning prop shakes the frame once per turn, and three times per turn as each blade of a tri-blade passes. Before the first flight I guessed the weight at 750 to 900 g, which put hover safely between mode 10 (171 Hz) and mode 11 (277 Hz).",
      "Then I flew it and logged the gyro at 1.6 kHz with Betaflight's blackbox. With Claude I built a decoder for the raw log files and mapped the gyro noise against throttle. The loudest noise is a line that climbs with motor speed, from 139 Hz at 19% output to 184 Hz at 35%. That is the props' once-per-turn shake. In normal flight it sat near 144 Hz (about 8,600 RPM), well below my guess.",
      "The reason was the weight. The quad weighs 481 g, not 750 to 900 g, and at that weight the bench data puts hover at 9,300 to 10,500 RPM. So hover sits right on modes 8 to 10 (137 to 171 Hz) instead of in the gap above them. The frame model held up; the input I guessed did not. Betaflight's filters already cut the peak by 13 dB. The next step is to turn on bidirectional DShot so the RPM filter can follow the motor line exactly, then fly and log again."
    ],
    "cover": "assets/img/drone-frame.webp",
    "tint": "#e6d3d9",
    "coverOrbit": "35deg 62deg",
    "media": [
      {
        "type": "image",
        "src": "assets/img/build/drone-parts.webp",
        "caption": "1. The bare carbon parts on a checkerboard, ready to be photographed and traced into CAD"
      },
      {
        "type": "image",
        "src": "assets/img/build/drone-frame-assembled.webp",
        "caption": "2. The frame bolted together on my desk"
      },
      {
        "type": "image",
        "src": "assets/img/build/drone-built.webp",
        "caption": "3. Built up: motors, a SpeedyBee F405 stack, receiver and camera, with the motor wires run down the arms"
      },
      {
        "type": "model",
        "src": "assets/models/drone-frame.glb",
        "orbit": "35deg 62deg auto",
        "caption": "My Onshape assembly of the frame, built from the photo-traced parts. It is the same model I ran in Ansys"
      },
      {
        "type": "image",
        "src": "assets/files/drone-frame/photo2cad-pipeline.webp",
        "caption": "photo2cad.py on one photo of the bottom plate: checkerboard corners found, photo flattened to scale, plate separated and traced to DXF"
      },
      {
        "type": "code",
        "src": "assets/files/drone-frame/photo2cad.py",
        "caption": "photo2cad.py: photo of flat parts to DXF, STL and STEP"
      },
      {
        "type": "image",
        "src": "assets/files/drone-frame/mode_shift.webp",
        "caption": "Natural frequencies of the bare frame, with motors, and with battery and stack. Open circles are approximate"
      },
      {
        "type": "video",
        "src": "assets/files/drone-frame/mode7-hd.mp4",
        "loop": true,
        "caption": "Mode 7, 74 Hz: the arms flap while the middle stays still. It sits below idle, so flying never excites it"
      },
      {
        "type": "video",
        "src": "assets/files/drone-frame/mode8-hd.mp4",
        "loop": true,
        "caption": "Mode 8, 137 Hz: arms flapping with some top plate movement. The props reach it just below hover"
      },
      {
        "type": "video",
        "src": "assets/files/drone-frame/mode11-hd.mp4",
        "loop": true,
        "caption": "Mode 11, 277 Hz: the plates move apart and together, most of all under the flight controller. The first mode above hover"
      },
      {
        "type": "image",
        "src": "assets/files/drone-frame/campbell_diagram-481g.webp",
        "wide": true,
        "caption": "Campbell diagram: motor speed against frame modes. For the real 481 g, hover and the speed measured in flight both sit on modes 8 to 10"
      },
      {
        "type": "image",
        "src": "assets/files/drone-frame/gyro_noise_map.webp",
        "wide": true,
        "caption": "Maiden flight: gyro noise against motor output. The bright line climbing with throttle is the props; dashed lines are the predicted frame modes"
      },
      {
        "type": "image",
        "src": "assets/files/drone-frame/gyro_spectrum.webp",
        "wide": true,
        "caption": "Gyro spectrum over 89 s of flight, before and after Betaflight's filters. The motor peak at 157 Hz lands on mode 9"
      },
      {
        "type": "file",
        "src": "assets/files/drone-frame/drone-frame-step.zip",
        "caption": "Download the STEP files (my Onshape assembly and each traced part)"
      }
    ]
  },
  {
    "id": "line-robot",
    "title": "Line drawing robot",
    "when": "Fall 2026",
    "where": "MECHENG 2C04, McMaster (team of four)",
    "tags": [
      "Onshape",
      "GD&T",
      "Mechanism design",
      "3D printing"
    ],
    "summary": "A robot that draws lines in a set pattern with a single motor driving the wheels and lifting the marker. We took first place overall in weight and size in the class competition.",
    "body": [
      "The brief was a robot that draws lines in a designated pattern. We ran everything off one servo: a GT2 belt carries its motion to the drive axle, and the same drive turns a cam lobe that lifts and drops the marker, so the pen moves in step with the wheels.",
      "Doing it all with one motor kept the robot small and light, and we took first place overall in weight and size in the class competition.",
      "I drew the cam lobe with full GD&T: the pen-lift profile, the 40-tooth GT2 pulley built into it, and the mounting holes, toleranced for printing in PETG."
    ],
    "cover": "assets/img/line-robot.webp",
    "tint": "#b9cdf0",
    "coverOrbit": "32deg 68deg",
    "media": [
      {
        "type": "model",
        "src": "assets/models/line-robot.glb",
        "orbit": "35deg 65deg auto",
        "caption": "Full assembly: servo, belt drive, cam lobe and pen holder"
      },
      {
        "type": "drawing",
        "pages": [
          "assets/drawings/cam-lobe-1.png",
          "assets/drawings/cam-lobe-2.png",
          "assets/drawings/cam-lobe-3.png",
          "assets/drawings/cam-lobe-4.png"
        ],
        "pdf": "assets/drawings/cam-lobe.pdf",
        "caption": "Cam lobe drawing with GD&T, 4 sheets"
      }
    ]
  },
  {
    "id": "hf-printhead",
    "title": "Multicolour toolhead for a belt printer",
    "when": "2025–2026",
    "where": "Personal project",
    "tags": [
      "Onshape",
      "SLA printing",
      "Mechanism design"
    ],
    "summary": "A toolhead I designed to get multicolour and multi-material printing working on a belted printer: SLA-printed body, Phaetus Rapido UHF hotend, and a built-in filament cutter.",
    "body": [
      "Belt printers can print parts of any length, but they normally run one filament. To swap colours or materials mid-print, the old filament has to be cut cleanly above the hotend before the next one loads, so I built the cutter into the toolhead.",
      "The toolhead body is SLA printed. It carries a Phaetus Rapido UHF hotend (heater core, heatsink, heatbreak clamp, thermistor and heater cartridge) and a lever-driven filament cutter on top."
    ],
    "cover": "assets/img/hf-printhead-v2.webp",
    "tint": "#f2d0c4",
    "coverOrbit": "215deg 70deg",
    "media": [
      {
        "type": "model",
        "src": "assets/models/hf-printhead-v2.glb",
        "orbit": "215deg 70deg auto",
        "caption": "Toolhead with hotend and cutter"
      }
    ]
  },
  {
    "id": "rocketry-payload",
    "title": "Rocketry payload",
    "when": "Fall 2026",
    "where": "McMaster Rocketry",
    "tags": [
      "Drawings",
      "Machining",
      "Aluminum 6061",
      "Ansys Mechanical",
      "Python"
    ],
    "summary": "Our payload breaks and rejoins tensile coupons mid-flight. I modified the actuator base for a shorter-stroke actuator, drew it up for the machine shop, and simulated how the rocket's vibration reaches the experiments.",
    "body": [
      "The payload fractures tensile coupons during the flight and rejoins them, so we can see how the material behaves under real launch loads. I worked on the deformation models for the coupons and on bringing the payload's weight down, with parts designed for 3-axis CNC.",
      "This drawing changes the actuator base to fit a 40 mm stroke actuator instead of a 50 mm one: 5 mm milled off each end to a final length of 75 mm, with the four M3 holes left exactly where they are. The notes are in English and Chinese because the part was going to an overseas shop.",
      "In December 2026 I ran a vibration study of the whole payload bus in Ansys Mechanical. The three test modules sit on 3D-printed ASA plates stacked between four aluminum struts, and I wanted to know how much of the rocket's vibration gets through those plates.",
      "To fit the model under the 128,000-node limit of the student version, I took out the small parts and put their weight back as point masses. I built Python scripts with Claude, Anthropic's AI assistant, that compare the full and simplified Onshape assemblies, log the mass and position of everything removed, and place it in Ansys at the right spot.",
      "A modal analysis gave the natural frequencies, then I shook the base at 1 g from 20 to 1000 Hz in each direction. Two frequencies stand out. Near 58 Hz the whole bus sways on its struts and the top plate shakes about 26 times as hard as the base. Near 514 Hz, shaking up and down, the middle plate reaches about 37 times.",
      "These are predictions, not measurements. The stiffness of the printed ASA (1.2 GPa) and the damping (2%) are estimates. When I tried stiffnesses from 0.8 to 2.0 GPa, the sway only moved from 55 to 62 Hz, but the modes where the modules rock on their plates moved from about 235 to 345 Hz. Next I'll bend-test a printed strip to get the real stiffness and compare the model with full-rate flight data."
    ],
    "cover": "assets/img/payload-bus.webp",
    "tint": "#e8d6b2",
    "coverOrbit": "30deg 75deg",
    "media": [
      {
        "type": "model",
        "src": "assets/models/payload-bus.glb",
        "orbit": "30deg 75deg auto",
        "caption": "The payload bus: three fracture test modules stacked between four aluminum struts"
      },
      {
        "type": "image",
        "src": "assets/files/rocketry-payload/render-module.webp",
        "caption": "The modules up close. The yellow parts are the test specimens, and each module has its own stepper motor and lead screw"
      },
      {
        "type": "image",
        "src": "assets/files/rocketry-payload/render-top.webp",
        "caption": "The top bulkhead, with its U-bolt and mounting hardware"
      },
      {
        "type": "image",
        "src": "assets/img/payload-on-plate.png",
        "caption": "Payload mechanism on its mounting plate (Onshape)"
      },
      {
        "type": "image",
        "src": "assets/img/payload-mechanism.png",
        "caption": "Mechanism on its own: stepper motor, lead screw and coupon holder"
      },
      {
        "type": "drawing",
        "pages": [
          "assets/drawings/actuator-base-1.png",
          "assets/drawings/actuator-base-2.png"
        ],
        "pdf": "assets/drawings/actuator-base.pdf",
        "caption": "Actuator base, 2 sheets"
      },
      {
        "type": "image",
        "src": "assets/files/rocketry-payload/mode-57hz.webp",
        "caption": "57 Hz: the whole bus sways on its struts, and the top moves most. The colours compare parts with each other; the mm values are not real movement"
      },
      {
        "type": "image",
        "src": "assets/files/rocketry-payload/mode-244hz.webp",
        "caption": "244 Hz: the struts bow, and the middle and bottom modules move most"
      },
      {
        "type": "video",
        "src": "assets/files/rocketry-payload/mode-shapes.mp4",
        "loop": true,
        "caption": "The same two shapes moving, slowed down. The movement is exaggerated so you can see it"
      },
      {
        "type": "image",
        "src": "assets/files/rocketry-payload/plate-vibration.webp",
        "wide": true,
        "caption": "How hard each printed plate shakes compared with the base. Above the 1× line, the plate shakes harder than the base. The other sideways direction looks nearly the same"
      },
      {
        "type": "code",
        "src": "assets/files/rocketry-payload/log_removed.py",
        "caption": "log_removed.py: logs the mass, position and mounting faces of parts removed from an Onshape assembly"
      },
      {
        "type": "file",
        "src": "assets/files/rocketry-payload/payload-bus-vibration-writeup.pdf",
        "caption": "Read the write-up: what I did, the assumptions and why (PDF)"
      },
      {
        "type": "file",
        "src": "assets/files/rocketry-payload/payload-bus-fea-scripts.zip",
        "caption": "Download the Onshape and Ansys scripts, with a README"
      }
    ]
  },
  {
    "id": "scan-colours",
    "title": "PS4 Slim board: colour scan to CAD",
    "when": "2026",
    "where": "Personal",
    "tags": [
      "Python",
      "FeatureScript",
      "3D scanning"
    ],
    "summary": "A low-poly scan of a PS4 Slim motherboard lost its mounting holes, but the scan's colours still showed them. Onshape can't import coloured meshes, so I wrote a script to bring the colours across.",
    "body": [
      "This started as a 3D printed enclosure for a PS4 Slim motherboard. I scanned the board, but at low poly the mounting holes didn't come through in the geometry. They did show up in the scan's colours, so I needed those colours inside CAD.",
      "Onshape can't import coloured meshes, so I needed a way to colour every triangle without ending up with thousands of parts. I wrote a Python script that samples the scan's texture, groups it into 16 colours and cuts the mesh into one part per colour. A custom Onshape feature (FeatureScript) then gives each part its colour, so the board still looks like a board inside CAD and I can design the enclosure around the holes."
    ],
    "cover": "assets/img/ps4-slim-board.webp",
    "tint": "#d9d0ef",
    "recolor": false,
    "media": [
      {
        "type": "model",
        "src": "assets/models/ps4-slim-board.glb",
        "recolor": false,
        "caption": "PS4 Slim motherboard scan"
      },
      {
        "type": "code",
        "src": "assets/files/scan-colours/ScanColours.fs",
        "caption": "Onshape FeatureScript: paints each part from the colour table"
      },
      {
        "type": "code",
        "src": "assets/files/scan-colours/bake_scan_colours.py",
        "caption": "Python: samples the texture, groups 16 colours, splits the mesh"
      },
      {
        "type": "file",
        "src": "assets/files/scan-colours/ScanColours.template.fs",
        "caption": "FeatureScript template the Python script fills in"
      }
    ]
  },
  {
    "id": "backup-sensor",
    "title": "Automotive backup sensor",
    "when": "2025",
    "where": "Personal project",
    "tags": [
      "KiCad",
      "ESP32",
      "Arduino C++",
      "Python"
    ],
    "summary": "A parking sensor for a 2011 Toyota Corolla: three ultrasonic sensors across the rear bumper, two boards I designed in KiCad, and a round screen that shows the closest distance in green, yellow or red.",
    "body": [
      "A parking sensor for a 2011 Toyota Corolla. Three waterproof SR04M ultrasonic sensors sit across the rear bumper, and a 1.28 inch round screen up front shows how far away the closest thing is, to the nearest 5 cm.",
      "I designed both boards in KiCad. The sensor board lives at the back: it takes the three sensors and its own 5 V supply, and sends everything forward over a single Ethernet cable, with each signal sharing a twisted pair with a ground wire. The display board up front holds an ESP32 dev board, the other RJ45 jack and a 7-pin JST connector for the screen.",
      "To get by with one echo pin and one cable, each sensor's echo line goes through a 1N4148 diode onto a shared line with a 10k pull-down. The ESP32 pings the sensors one at a time, 50 ms apart so they don't hear each other, times the echo that comes back and shows the closest of the three.",
      "The number is green when the way is clear, yellow under 50 cm and red under 20 cm, where STOP comes up too. A bar along the bottom fills as you get closer, and if all three sensors time out the screen shows dashes instead of freezing on an old reading.",
      "I logged real readings from the sensors and processed them in Python to tune the thresholds, catch bad readings and check the results. The firmware improved measurement accuracy by about 10%, and the boards went through three prototypes along the way."
    ],
    "cover": "assets/img/backup-sensor.webp",
    "tint": "#cfe0d8",
    "recolor": false,
    "media": [
      {
        "type": "image",
        "src": "assets/img/build/backup-sensor-built.webp",
        "wide": true,
        "caption": "The real boards on my bench: the sensor board with all three SR04M modules plugged in, linked by Ethernet cable to the display board with the ESP32 and round screen"
      },
      {
        "type": "image",
        "src": "assets/img/build/backup-sensor-diodes.webp",
        "caption": "Close-up: one of the 1N4148 diodes that share the echo line, next to the 10k pull-down"
      },
      {
        "type": "image",
        "src": "assets/img/build/backup-sensor-display.webp",
        "caption": "Close-up: the display board, with the ESP32 and the 7-pin JST harness to the screen"
      },
      {
        "type": "model",
        "src": "assets/models/backup-sensor-rear.glb",
        "orbit": "20deg 55deg auto",
        "recolor": false,
        "caption": "Sensor board: three sensor sockets, the diode OR on the echo lines, power in and the RJ45 out. Turn it over for a note on the back"
      },
      {
        "type": "model",
        "src": "assets/models/backup-sensor-display.glb",
        "orbit": "20deg 55deg auto",
        "recolor": false,
        "caption": "Display board: sockets for an ESP32 dev board, the RJ45 from the sensors and a 7-pin JST for the round screen"
      },
      {
        "type": "image",
        "src": "assets/img/backup-sensor-screens.webp",
        "caption": "The three screen states, redrawn from the firmware: clear, under 50 cm, and under 20 cm"
      },
      {
        "type": "code",
        "src": "assets/files/backup-sensor/backup_sensor.ino",
        "caption": "ESP32 firmware: pings the three sensors in turn and draws the closest distance"
      }
    ]
  },
  {
    "id": "bottle-opener",
    "title": "3D-printed bottle opener",
    "when": "Fall 2026",
    "where": "MECHENG 2C04",
    "tags": [
      "Onshape",
      "GD&T",
      "Costing"
    ],
    "summary": "Designed and printed under a 40 g filament limit, force-tested, costed, then redesigned to cut cost. Finished with a toleranced and a GD&T drawing set."
  },
  {
    "id": "snack-tracker",
    "title": "Office snack tracker",
    "when": "",
    "where": "Personal",
    "tags": [
      "YOLO",
      "Python"
    ],
    "summary": "Trained YOLO models to spot someone taking a snack and leaving the kitchen with it, right about 90% of the time. A lot of the code was AI-assisted; the data collection and training were the part I learned from."
  },
  {
    "id": "nozzle-calibration",
    "title": "Nozzle offset calibration",
    "when": "",
    "where": "",
    "tags": [
      "Computer vision",
      "C++",
      "Linux"
    ],
    "summary": "Vision software that finds each nozzle on a multi-nozzle printer and works out the axis offsets, tested to ±0.01 mm."
  },
  {
    "id": "frc",
    "title": "Arctos Robotics (FIRST)",
    "when": "2021–2025",
    "where": "Mechanical lead",
    "tags": [
      "CAD",
      "Prototyping"
    ],
    "summary": "Mechanical lead for four seasons: design, testing, and teaching newer members CAD. One of those seasons we qualified for the World Championship."
  }
];
