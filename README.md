# 4X5TW Ground Station
My personal amateur satellite ground station: the software, the RF chain, and the physical station design.
Builds on my high school final project, [GSA – Ground Station Automation](https://github.com/Ground-Station-Organization-24-25/GSA-Repository), and goes beyond it.

## Goals
- Receive, decode and communicate with amateur and cubesat satellites
- Manual operation first, then full automation (tracking, rotator control, pass scheduling)
- Hardware-agnostic: works with any antenna rotator, antenna system and SDR
- A permanent home station: antenna and rotator on the roof, electronics indoors

## Software features
- Auto-detects and verifies hardware ports on setup
- Clear alerts on hardware disconnects instead of silent retries
- Simulation mode: runs and can be tested with no hardware connected
- Self-contained runtime (radioconda), runs on any computer without a system install

## Station design
![System map](docs/system-map.png)
- Fixed dual-band VHF/UHF Yagi on a heavy-duty az/el rotator
- LimeSDR, computer and TX amplifier indoors; RX preamp near the antenna
- Planned VHF/UHF relay switching and TX/RX path switching
- Built in two phases: manual communication, then automation

## Tech
Python · GNU Radio · LimeSDR / RTL-SDR · AX.25 · radioconda

## Status
In progress: software in development, hardware in planning.
