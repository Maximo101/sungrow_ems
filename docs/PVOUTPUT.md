# PVOutput.org upload (optional)

<p align="center">
  <img src="https://raw.githubusercontent.com/Maximo101/sungrow_ems/main/docs/pvoutput.png" alt="PVOutput.org example of live data">
</p>

[PVOutput](https://pvoutput.org/) is a free online platform for sharing, tracking and comparing solar photovoltaic (PV) system generation and energy consumption data.

Off by default. Turn on **Enable PVOutput** during setup or in **Settings → Devices & services → Sungrow EMS → Configure**, then follow the steps:

1. **Account:** API key (with write access) and system ID from *pvoutput.org → Settings → API Settings*, account type (*Free* or *Donation*) and upload mode. They are checked against PVOutput before you continue.
2. **Live status** (default): uploads every 5, 10 or 15 minutes on the clock (or *Auto*, following the Status Interval of your PVOutput system). Sends **power** (`v2` + `v4`, recommended) or **energy** (`v1` + `v3`), plus temperature (`v5`) and grid voltage (`v6`). In energy mode you can send `v1` as the lifetime PV counter instead of today's total (PVOutput then works out the day itself). **Daily output** instead sends one summary a day (generation, consumption, export, peak power) at the time you choose; consumption and export need an iHomeManager.
3. **Values** (live status only): each parameter is *Auto* (the integration's own source), another source, or *Do not send*. Daily output always uses the sources below.

## Auto sources

| Parameter | Auto source |
|---|---|
| `v1` / `v2` | Daily PV generation / PV DC power |
| `v3` / `v4` | Daily consumption (needs an iHM) / iHM load power (inverter load power without an iHM) |
| `v5` | Inverter temperature (left out at exactly 0 °C, inverter asleep) |
| `v6` | iHM grid voltage A when in phase-to-neutral range (90–300 V), else inverter phase A voltage (automatically handles three-phase iHMs that report ~400 V line-to-line; left out below 90 V) |
| `v7`–`v12` (donation) | Any Home Assistant entity you pick; empty by default |
| `b1`–`b5` (donation) | Battery power (+ charging), SoC (inverter, else iHM), usable battery size, lifetime charge, lifetime discharge |

## Notes

- **PVOutput last upload** and **PVOutput donation status** sensors show what happened; they are removed again if you turn PVOutput off.
- The `sungrow_ems.pvoutput_push_now` action sends one upload straight away, to test the setup.
- A rate limit pauses uploads until PVOutput allows them again. If a donation lapses, uploads carry on with the standard values only.
- PVOutput is the only part of the integration that talks to the internet. It only reads values that were already polled and never touches the devices.

For more on PVOutput parameters and limits, see the [PVOutput documentation](https://pvoutput.org/help/index.html).
