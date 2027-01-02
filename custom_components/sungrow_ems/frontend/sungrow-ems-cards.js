/**
 * Sungrow EMS — Built-in Lovelace Cards
 *
 * Self-contained, zero-dependency Web Components registered automatically by
 * the Sungrow EMS Home Assistant integration:
 *   1. custom:sungrow-ems-solar-distribution-card  (Donut: Solar Distribution)
 *   2. custom:sungrow-ems-self-sufficiency-card    (Donut: Self Sufficiency)
 *   3. custom:sungrow-ems-daily-overview-card      (2-column Daily Overview grid)
 *   4. custom:sungrow-ems-energy-analysis-card     (00:00-24:00 Power Chart)
 *   5. custom:sungrow-ems-power-flow-card          (Animated SVG Live Power Flow)
 *   6. custom:sungrow-ems-energy-bar-card          (Day/Week/Month Stacked Energy Bars)
 *   7. custom:sungrow-ems-cost-card                (Compact Electricity Cost Summary)
 *   8. custom:sungrow-ems-planner-card             (Compact Overnight Load & Surplus Planner)
 *   9. custom:sungrow-ems-energy-distribution-card (Period Energy Distribution Flow Diagram)
 *  10. custom:sungrow-ems-free-energy-card         (Compact Free-Energy Window & Active Consumption)
 *  11. custom:sungrow-ems-phase-loads-card         (Three-Phase Live Load & Daily Energy Breakdown)
 */

(() => {
  "use strict";

  const COLORS = {
    solar: "#F59322",      // Warm orange (PV generation / Self-sufficient)
    home: "#EAB308",       // Golden yellow (Home usage / PV to home)
    battery: "#2EB872",    // Emerald green (Battery charge / discharge / PV to battery)
    grid: "#5B84F6",       // Cornflower blue (Grid import / Purchased)
    gridExport: "#2BB6C6", // Cyan (Grid export / Feed-in)
    ev: "#A855F7",         // Purple (EV charger / auxiliary)
    soc: "#2DD4BF",        // Teal (Battery SoC)
    inactive: "#94A3B8",   // Slate grey (Idle / no generation)
    tariffIn: "#B8956A",   // Warm tan (Consumption tariff, optional)
    tariffOut: "#2BB6C6",  // Cyan (Feed-in tariff, optional)
  };

  const DEFAULT_ENTITIES = {
    pvToHomePct: "sensor.sungrow_ems_inverter_daily_consumption_from_pv_percentage",
    pvToBatteryPct: "sensor.sungrow_ems_inverter_battery_charged_from_pv_percentage",
    pvToGridPct: "sensor.sungrow_ems_inverter_daily_export_to_grid_percentage",
    selfSufficientPct: "sensor.sungrow_ems_inverter_self_sufficient_percentage",
    purchasedPct: "sensor.sungrow_ems_inverter_purchased_percentage",
    dailyPv: "sensor.sungrow_ems_inverter_daily_pv_generation",
    dailyConsumption: "sensor.sungrow_ems_inverter_daily_consumption",
    dailyDischarge: "sensor.sungrow_ems_inverter_daily_battery_discharge",
    dailyCharge: "sensor.sungrow_ems_inverter_daily_battery_charge",
    dailyImport: "sensor.sungrow_ems_ihomemanager_daily_import",
    dailyExport: "sensor.sungrow_ems_ihomemanager_daily_export",
    batterySoc: "sensor.sungrow_ems_inverter_battery_soc",
    batteryUsable: "sensor.sungrow_ems_inverter_battery_usable_energy",
    pvPower: "sensor.sungrow_ems_inverter_pv_dc_power",
    loadPower: "sensor.sungrow_ems_ihomemanager_load_power",
    loadPowerFallback: "sensor.sungrow_ems_inverter_load_power",
    gridPower: "sensor.sungrow_ems_ihomemanager_grid_active_power",
    gridPowerFallback: "sensor.sungrow_ems_inverter_export_power",
    batteryPower: "sensor.sungrow_ems_inverter_battery_power",
    batteryStatus: "sensor.sungrow_ems_inverter_battery_status",
    timeToFull: "sensor.sungrow_ems_inverter_time_until_fully_charged",
    timeToEmpty: "sensor.sungrow_ems_inverter_time_until_fully_discharged",
    evPower: "sensor.sungrow_ems_ihomemanager_ev_charger_power",
    ac22Power: "sensor.sungrow_ems_ev_charger_charging_power",
    totalPv: "sensor.sungrow_ems_inverter_total_pv_generation",
    totalDischarge: "sensor.sungrow_ems_inverter_total_battery_discharge",
    totalCharge: "sensor.sungrow_ems_inverter_total_battery_charge_cumulative",
    totalImport: "sensor.sungrow_ems_ihomemanager_grid_import_safe",
    totalImportFallback: "sensor.sungrow_ems_inverter_total_import_inverter",
    totalExport: "sensor.sungrow_ems_ihomemanager_grid_export_safe",
    totalExportFallback: "sensor.sungrow_ems_inverter_total_export_inverter",
    totalEvCharge: "sensor.sungrow_ems_ihomemanager_total_ev_charge_energy",
    ac22TotalEnergy: "sensor.sungrow_ems_ev_charger_total_charged_energy",
    freeEnergyActive: "binary_sensor.sungrow_ems_ihomemanager_free_energy_active",
    freeEnergyUsed: "sensor.sungrow_ems_ihomemanager_free_energy_used",
    freeEnergyRemaining: "sensor.sungrow_ems_ihomemanager_free_energy_remaining",
    gridImportPower: "sensor.sungrow_ems_ihomemanager_active_import_from_grid",
    currentPrice: "sensor.sungrow_ems_ihomemanager_current_electricity_price",
    currentFit: "sensor.sungrow_ems_ihomemanager_current_feed_in_tariff",
    dailyNetCost: "sensor.sungrow_ems_ihomemanager_daily_net_cost",
    yesterdayNetCost: "sensor.sungrow_ems_ihomemanager_yesterday_net_cost",
    totalCost: "sensor.sungrow_ems_ihomemanager_total_electricity_cost",
    totalCredit: "sensor.sungrow_ems_ihomemanager_total_export_credit",
    predictedOvernightLoad: "sensor.sungrow_ems_ihomemanager_predicted_overnight_load",
    requiredOvernightSoc: "sensor.sungrow_ems_ihomemanager_required_overnight_soc",
    exportableSurplusKwh: "sensor.sungrow_ems_ihomemanager_exportable_battery_surplus",
    exportableSurplusSoc: "sensor.sungrow_ems_ihomemanager_exportable_surplus_soc",
    estimatedSunriseSoc: "sensor.sungrow_ems_ihomemanager_estimated_sunrise_soc",
    backupPhaseAPower: "sensor.sungrow_ems_inverter_backup_phase_a_power",
    backupPhaseBPower: "sensor.sungrow_ems_inverter_backup_phase_b_power",
    backupPhaseCPower: "sensor.sungrow_ems_inverter_backup_phase_c_power",
    backupPhaseAHousePower: "sensor.sungrow_ems_inverter_backup_phase_a_house_power",
    backupPhaseBHousePower: "sensor.sungrow_ems_inverter_backup_phase_b_house_power",
    backupPhaseCHousePower: "sensor.sungrow_ems_inverter_backup_phase_c_house_power",
    dailyBackupPhaseAEnergy: "sensor.sungrow_ems_inverter_daily_backup_phase_a_energy",
    dailyBackupPhaseBEnergy: "sensor.sungrow_ems_inverter_daily_backup_phase_b_energy",
    dailyBackupPhaseCEnergy: "sensor.sungrow_ems_inverter_daily_backup_phase_c_energy",
  };

  /* ------------------------------------------------------------------ *
   * Shared helpers
   * ------------------------------------------------------------------ */

  function findEntity(hass, preferred, suffix) {
    const candidates = Array.isArray(preferred) ? preferred : [preferred];
    if (hass && hass.states) {
      for (const id of candidates) {
        if (id && id in hass.states) return id;
      }
      if (suffix) {
        const keys = Object.keys(hass.states);
        const sungrowMatch = keys.find(
          (k) => k.startsWith("sensor.") && k.includes("sungrow") && k.endsWith(suffix)
        );
        if (sungrowMatch) return sungrowMatch;
        const anyMatch = keys.find((k) => k.startsWith("sensor.") && k.endsWith(suffix));
        if (anyMatch) return anyMatch;
      }
    }
    return candidates[0] || "";
  }

  function findOptionalEntity(hass, preferred, suffix, domain = "sensor") {
    const candidates = Array.isArray(preferred) ? preferred : [preferred];
    if (!hass || !hass.states) return "";
    for (const id of candidates) {
      if (id && id in hass.states) return id;
    }
    if (suffix) {
      const prefix = `${domain}.`;
      const keys = Object.keys(hass.states);
      const sungrowMatch = keys.find(
        (k) => k.startsWith(prefix) && k.includes("sungrow") && k.endsWith(suffix)
      );
      if (sungrowMatch) return sungrowMatch;
    }
    return "";
  }

  function getPowerWatts(hass, entityId) {
    const val = getNumericState(hass, entityId);
    if (val === null) return null;
    const unit = String(getUnit(hass, entityId, "W")).trim().toLowerCase();
    return unit === "kw" ? val * 1000 : val;
  }

  function formatPower(watts) {
    if (watts === null || watts === undefined || !Number.isFinite(watts)) return "--";
    const abs = Math.abs(watts);
    if (abs >= 1000) return `${(watts / 1000).toFixed(2)} kW`;
    return `${Math.round(watts)} W`;
  }

  function getEnergyKwh(hass, entityId) {
    const val = getNumericState(hass, entityId);
    if (val === null) return null;
    const unit = String(getUnit(hass, entityId, "kWh")).trim().toLowerCase();
    if (unit === "wh") return val / 1000;
    if (unit === "mwh") return val * 1000;
    return val;
  }

  function formatEnergy(kwh) {
    if (kwh === null || kwh === undefined || !Number.isFinite(kwh)) return "--";
    const abs = Math.abs(kwh);
    if (abs >= 10000) return `${(kwh / 1000).toFixed(1)} MWh`;
    if (abs >= 1000) return `${(kwh / 1000).toFixed(2)} MWh`;
    if (abs >= 100) return `${Math.round(kwh)} kWh`;
    return `${kwh.toFixed(1)} kWh`;
  }

  function formatCurrency(val, currency = "$", decimals = 2) {
    if (val === null || val === undefined || !Number.isFinite(val)) return "--";
    const sign = val < 0 ? "-" : "";
    const abs = Math.abs(val).toFixed(decimals);
    const sym = currency === "AUD" || currency === "USD" || currency === "CAD" || currency === "NZD" ? "$" : currency === "EUR" ? "€" : currency === "GBP" ? "£" : currency;
    if (sym.length === 1) return `${sign}${sym}${abs}`;
    return `${sign}${abs} ${sym}`;
  }

  function getNumericState(hass, entityId) {
    if (!hass || !entityId || !hass.states || !(entityId in hass.states)) return null;
    const raw = hass.states[entityId].state;
    if (raw === "unavailable" || raw === "unknown" || raw === "" || raw == null) return null;
    const num = Number(raw);
    return Number.isFinite(num) ? num : null;
  }

  function getUnit(hass, entityId, fallback = "") {
    if (!hass || !entityId || !hass.states || !(entityId in hass.states)) return fallback;
    return hass.states[entityId].attributes?.unit_of_measurement ?? fallback;
  }

  function getFriendlyName(hass, entityId, fallback = "") {
    if (!hass || !entityId || !hass.states || !(entityId in hass.states)) return fallback;
    return hass.states[entityId].attributes?.friendly_name || fallback;
  }

  function formatValue(val, decimals = 1) {
    if (val === null || val === undefined || !Number.isFinite(val)) return "--";
    if (decimals === 0) return String(Math.round(val));
    const fixed = val.toFixed(decimals);
    return fixed.endsWith(".0") && Math.abs(val) >= 100 ? String(Math.round(val)) : fixed;
  }

  function formatCompactValue(val, unit) {
    if (val === null || val === undefined || !Number.isFinite(val)) return "--";
    if (unit === "%") return String(Math.round(val));
    if (Math.abs(val) < 0.05) return "0";
    if (unit === "W") return String(Math.round(val));
    return val.toFixed(1).replace(/\.0$/, "");
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function openMoreInfo(el, entityId) {
    if (!entityId) return;
    el.dispatchEvent(
      new CustomEvent("hass-more-info", {
        bubbles: true,
        composed: true,
        detail: { entityId },
      })
    );
  }

  function polarToCartesian(cx, cy, r, angleDeg) {
    const rad = ((angleDeg - 90) * Math.PI) / 180;
    return {
      x: cx + r * Math.cos(rad),
      y: cy + r * Math.sin(rad),
    };
  }

  function describeDonutArc(cx, cy, r, startAngle, endAngle) {
    const start = polarToCartesian(cx, cy, r, endAngle);
    const end = polarToCartesian(cx, cy, r, startAngle);
    const largeArc = endAngle - startAngle > 180 ? 1 : 0;
    return `M ${start.x.toFixed(2)} ${start.y.toFixed(2)} A ${r} ${r} 0 ${largeArc} 0 ${end.x.toFixed(2)} ${end.y.toFixed(2)}`;
  }

  /* ------------------------------------------------------------------ *
   * Base class for Donut Cards (Solar Distribution & Self Sufficiency)
   * ------------------------------------------------------------------ */

  class SungrowDonutBaseCard extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this._config = {};
      this._hass = null;
      this._hoveredIndex = null;
      this._lastSig = null;
    }

    setConfig(config) {
      this._config = { ...config };
      this._lastSig = null;
      this._render();
    }

    set hass(hass) {
      this._hass = hass;
      const items = this._getItems();
      const sig = items
        .map((it) => {
          const v =
            it.valueOverride !== undefined
              ? it.valueOverride
              : getNumericState(hass, it.entity);
          return `${it.entity}:${v}:${it.color}:${it.label}`;
        })
        .join("|");
      if (sig !== this._lastSig) {
        this._lastSig = sig;
        this._render();
      }
    }

    getCardSize() {
      return 5;
    }

    getGridOptions() {
      return {
        rows: 5,
        columns: 6,
        min_rows: 4,
        min_columns: 4,
      };
    }

    _getItems() {
      return [];
    }

    _getDefaultTitle() {
      return "Sungrow EMS";
    }

    _render() {
      if (!this.shadowRoot) return;
      const title = this._config.title || this._getDefaultTitle();
      const headerLayout = this._config.header_layout || "columns";
      const showSliceLabels = this._config.show_slice_labels !== false;
      const items = this._getItems();

      const values = items.map((it) => {
        const num =
          it.valueOverride !== undefined
            ? it.valueOverride
            : getNumericState(this._hass, it.entity);
        return {
          ...it,
          value: num !== null ? Math.max(0, num) : null,
          displayLabel: it.label || getFriendlyName(this._hass, it.entity, it.fallbackLabel),
        };
      });

      const validValues = values.filter((v) => v.value !== null);
      const total = validValues.reduce((acc, v) => acc + v.value, 0);

      // Build SVG donut
      const cx = 110;
      const cy = 110;
      const r = 74;
      const strokeWidth = 36;
      const nonZero = values
        .map((v, idx) => ({ ...v, idx }))
        .filter((v) => v.value !== null && v.value > 0);

      let svgSlices = "";
      let svgLabels = "";

      if (total <= 0 || nonZero.length === 0) {
        svgSlices = `<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="var(--divider-color, rgba(128,128,128,0.22))" stroke-width="${strokeWidth}" />`;
        const centerText = validValues.length === 0 ? "--" : "0%";
        svgLabels = `<text x="${cx}" y="${cy}" text-anchor="middle" dominant-baseline="central" class="empty-label">${centerText}</text>`;
      } else if (nonZero.length === 1) {
        const only = nonZero[0];
        const pct = Math.round(only.value);
        const safeColor = escapeHtml(only.color);
        svgSlices = `<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="${safeColor}" stroke-width="${strokeWidth}" class="slice" data-index="${only.idx}" data-entity="${escapeHtml(only.entity)}"><title>${escapeHtml(only.displayLabel)}: ${pct}%</title></circle>`;
        if (showSliceLabels) {
          const pos = polarToCartesian(cx, cy, r, 180);
          svgLabels = `<text x="${pos.x.toFixed(1)}" y="${pos.y.toFixed(1)}" text-anchor="middle" dominant-baseline="central" class="slice-label">${pct}</text>`;
        }
      } else {
        const gapDeg = 2.2;
        let currentAngle = 0;
        for (const slice of nonZero) {
          const sweep = (slice.value / total) * 360;
          const startAngle = currentAngle + gapDeg / 2;
          const endAngle = currentAngle + sweep - gapDeg / 2;
          const midAngle = currentAngle + sweep / 2;
          const pct = Math.round(slice.value);

          if (endAngle > startAngle) {
            const pathD = describeDonutArc(cx, cy, r, startAngle, endAngle);
            svgSlices += `<path d="${pathD}" fill="none" stroke="${escapeHtml(slice.color)}" stroke-width="${strokeWidth}" class="slice" data-index="${slice.idx}" data-entity="${escapeHtml(slice.entity)}"><title>${escapeHtml(slice.displayLabel)}: ${pct}%</title></path>`;
          }
          if (showSliceLabels && sweep >= 22) {
            const pos = polarToCartesian(cx, cy, r, midAngle);
            svgLabels += `<text x="${pos.x.toFixed(1)}" y="${pos.y.toFixed(1)}" text-anchor="middle" dominant-baseline="central" class="slice-label">${pct}</text>`;
          }
          currentAngle += sweep;
        }
      }

      const colCount = Math.min(values.length, 3);
      const statsHtml = values
        .map((v, idx) => {
          const numStr = v.value !== null ? String(Math.round(v.value)) : "--";
          const safeColor = escapeHtml(v.color);
          return `
            <div class="stat" data-index="${idx}" data-entity="${escapeHtml(v.entity)}" title="${escapeHtml(v.displayLabel)}">
              <div class="stat-value" style="color:${safeColor}">
                <span class="num">${numStr}</span><span class="unit">%</span>
              </div>
              <div class="stat-label">
                <span class="dot" style="background:${safeColor}"></span>
                <span class="label-text">${escapeHtml(v.displayLabel)}</span>
              </div>
            </div>
          `;
        })
        .join("");

      this.shadowRoot.innerHTML = `
        <style>
          :host {
            display: block;
            height: 100%;
          }
          ha-card {
            height: 100%;
            box-sizing: border-box;
            padding: 16px;
            display: flex;
            flex-direction: column;
            gap: 12px;
          }
          .header {
            font-size: 1.05rem;
            font-weight: 500;
            color: var(--primary-text-color);
            line-height: 1.3;
          }
          .stats {
            display: grid;
            gap: 10px 12px;
          }
          .stats.columns {
            grid-template-columns: repeat(${colCount}, minmax(0, 1fr));
          }
          .stats.stacked {
            grid-template-columns: 1fr;
          }
          .stat {
            cursor: pointer;
            border-radius: 8px;
            padding: 4px 6px;
            margin: -4px -6px;
            transition: background-color 0.15s ease;
          }
          .stat:hover {
            background: var(--secondary-background-color, rgba(128, 128, 128, 0.1));
          }
          .stat-value {
            display: flex;
            align-items: baseline;
            gap: 2px;
            line-height: 1.1;
          }
          .stat-value .num {
            font-size: 1.75rem;
            font-weight: 600;
            font-variant-numeric: tabular-nums;
          }
          .stat-value .unit {
            font-size: 0.9rem;
            font-weight: 500;
            color: var(--secondary-text-color);
          }
          .stat-label {
            display: flex;
            align-items: center;
            gap: 6px;
            margin-top: 4px;
            font-size: 0.8rem;
            color: var(--secondary-text-color);
            min-width: 0;
          }
          .dot {
            width: 8px;
            height: 8px;
            border-radius: 50%;
            flex: 0 0 8px;
          }
          .label-text {
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
          }
          .chart-wrap {
            flex: 1 1 auto;
            display: flex;
            align-items: center;
            justify-content: center;
            min-height: 160px;
          }
          svg.donut {
            width: 100%;
            max-width: 210px;
            max-height: 210px;
            height: auto;
            overflow: visible;
          }
          .slice {
            cursor: pointer;
            transition: opacity 0.15s ease, stroke-width 0.15s ease;
          }
          .slice:hover {
            opacity: 0.88;
            stroke-width: 39;
          }
          .slice-label {
            fill: #ffffff;
            font-size: 13px;
            font-weight: 700;
            pointer-events: none;
            paint-order: stroke;
            stroke: rgba(0, 0, 0, 0.35);
            stroke-width: 2px;
            stroke-linejoin: round;
          }
          .empty-label {
            fill: var(--secondary-text-color);
            font-size: 18px;
            font-weight: 600;
          }
        </style>
        <ha-card>
          <div class="header">${escapeHtml(title)}</div>
          <div class="stats ${headerLayout === "stacked" ? "stacked" : "columns"}">
            ${statsHtml}
          </div>
          <div class="chart-wrap">
            <svg class="donut" viewBox="0 0 220 220" role="img" aria-label="${escapeHtml(title)}">
              ${svgSlices}
              ${svgLabels}
            </svg>
          </div>
        </ha-card>
      `;

      this.shadowRoot.querySelectorAll("[data-entity]").forEach((node) => {
        node.addEventListener("click", () => {
          openMoreInfo(this, node.getAttribute("data-entity"));
        });
      });
    }
  }

  /* ------------------------------------------------------------------ *
   * Card 1: Solar Distribution
   * ------------------------------------------------------------------ */

  class SungrowSolarDistributionCard extends SungrowDonutBaseCard {
    static getStubConfig(hass) {
      return {
        title: "Solar Distribution",
        home_entity: findEntity(
          hass,
          DEFAULT_ENTITIES.pvToHomePct,
          "_daily_consumption_from_pv_percentage"
        ),
        battery_entity: findEntity(
          hass,
          DEFAULT_ENTITIES.pvToBatteryPct,
          "_battery_charged_from_pv_percentage"
        ),
        export_entity: findEntity(
          hass,
          DEFAULT_ENTITIES.pvToGridPct,
          "_daily_export_to_grid_percentage"
        ),
        header_layout: "columns",
        show_slice_labels: true,
      };
    }

    static getConfigForm() {
      return {
        schema: [
          { name: "title", selector: { text: {} } },
          { name: "home_entity", selector: { entity: { domain: "sensor" } } },
          { name: "battery_entity", selector: { entity: { domain: "sensor" } } },
          { name: "export_entity", selector: { entity: { domain: "sensor" } } },
          { name: "home_label", selector: { text: {} } },
          { name: "battery_label", selector: { text: {} } },
          { name: "export_label", selector: { text: {} } },
          {
            name: "header_layout",
            selector: {
              select: {
                mode: "dropdown",
                options: [
                  { value: "columns", label: "Side-by-side columns" },
                  { value: "stacked", label: "Stacked list" },
                ],
              },
            },
          },
          { name: "show_slice_labels", selector: { boolean: {} } },
        ],
        computeLabel: (schema) => {
          const labels = {
            title: "Card title",
            home_entity: "Home usage from PV (%)",
            battery_entity: "Battery charged from PV (%)",
            export_entity: "Exported to grid (%)",
            home_label: "Home label (optional)",
            battery_label: "Battery label (optional)",
            export_label: "Export label (optional)",
            header_layout: "Header layout",
            show_slice_labels: "Show values on donut slices",
          };
          return labels[schema.name] || schema.name;
        },
      };
    }

    _getDefaultTitle() {
      return "Solar Distribution";
    }

    _getItems() {
      const cfg = this._config;
      return [
        {
          entity:
            cfg.home_entity ||
            findEntity(
              this._hass,
              DEFAULT_ENTITIES.pvToHomePct,
              "_daily_consumption_from_pv_percentage"
            ),
          label: cfg.home_label || "Home",
          fallbackLabel: "Home",
          color: cfg.home_color || COLORS.home,
        },
        {
          entity:
            cfg.battery_entity ||
            findEntity(
              this._hass,
              DEFAULT_ENTITIES.pvToBatteryPct,
              "_battery_charged_from_pv_percentage"
            ),
          label: cfg.battery_label || "Battery",
          fallbackLabel: "Battery",
          color: cfg.battery_color || COLORS.battery,
        },
        {
          entity:
            cfg.export_entity ||
            findEntity(
              this._hass,
              DEFAULT_ENTITIES.pvToGridPct,
              "_daily_export_to_grid_percentage"
            ),
          label: cfg.export_label || "Export",
          fallbackLabel: "Export",
          color: cfg.export_color || COLORS.grid,
        },
      ];
    }
  }

  /* ------------------------------------------------------------------ *
   * Card 2: Self Sufficiency
   * ------------------------------------------------------------------ */

  class SungrowSelfSufficiencyCard extends SungrowDonutBaseCard {
    static getStubConfig(hass) {
      return {
        title: "Self Sufficiency",
        self_sufficient_entity: findEntity(
          hass,
          DEFAULT_ENTITIES.selfSufficientPct,
          "_self_sufficient_percentage"
        ),
        purchased_entity: findEntity(
          hass,
          DEFAULT_ENTITIES.purchasedPct,
          "_purchased_percentage"
        ),
        header_layout: "columns",
        show_slice_labels: true,
      };
    }

    static getConfigForm() {
      return {
        schema: [
          { name: "title", selector: { text: {} } },
          { name: "self_sufficient_entity", selector: { entity: { domain: "sensor" } } },
          { name: "purchased_entity", selector: { entity: { domain: "sensor" } } },
          { name: "free_energy_entity", selector: { entity: { domain: "sensor" } } },
          { name: "import_entity", selector: { entity: { domain: "sensor" } } },
          { name: "self_sufficient_label", selector: { text: {} } },
          { name: "free_energy_label", selector: { text: {} } },
          { name: "purchased_label", selector: { text: {} } },
          {
            name: "header_layout",
            selector: {
              select: {
                mode: "dropdown",
                options: [
                  { value: "columns", label: "Side-by-side columns" },
                  { value: "stacked", label: "Stacked list" },
                ],
              },
            },
          },
          { name: "show_slice_labels", selector: { boolean: {} } },
        ],
        computeLabel: (schema) => {
          const labels = {
            title: "Card title",
            self_sufficient_entity: "Self-sufficient (%)",
            purchased_entity: "Purchased (%)",
            free_energy_entity: "Free energy used (kWh, optional)",
            import_entity: "Daily grid import (kWh, optional)",
            self_sufficient_label: "Self-sufficient label (optional)",
            free_energy_label: "Free energy label (optional)",
            purchased_label: "Purchased label (optional)",
            header_layout: "Header layout",
            show_slice_labels: "Show values on donut slices",
          };
          return labels[schema.name] || schema.name;
        },
      };
    }

    _getDefaultTitle() {
      return "Self Sufficiency";
    }

    _getItems() {
      const cfg = this._config;
      const selfSuffEntity =
        cfg.self_sufficient_entity ||
        findEntity(
          this._hass,
          DEFAULT_ENTITIES.selfSufficientPct,
          "_self_sufficient_percentage"
        );
      const purchasedEntity =
        cfg.purchased_entity ||
        findEntity(
          this._hass,
          DEFAULT_ENTITIES.purchasedPct,
          "_purchased_percentage"
        );
      const freeEntity =
        cfg.free_energy_entity ||
        findOptionalEntity(
          this._hass,
          DEFAULT_ENTITIES.freeEnergyUsed,
          "_free_energy_used"
        );
      const importEntity =
        cfg.import_entity ||
        findOptionalEntity(
          this._hass,
          DEFAULT_ENTITIES.dailyImport,
          "_daily_import"
        );
      const consEntity =
        cfg.consumption_entity ||
        findOptionalEntity(
          this._hass,
          DEFAULT_ENTITIES.dailyConsumption,
          "_daily_consumption"
        );

      const purchasedVal = getNumericState(this._hass, purchasedEntity);
      const freeKwh = freeEntity ? getEnergyKwh(this._hass, freeEntity) : null;
      const importKwh = importEntity ? getEnergyKwh(this._hass, importEntity) : null;
      const consKwh = consEntity ? getEnergyKwh(this._hass, consEntity) : null;

      let freePct = 0;
      let adjustedPurchased;
      if (freeKwh !== null && freeKwh > 0 && purchasedVal !== null) {
        // Respect the configured daily cap_kwh attribute so over-cap import stays Purchased
        const capAttr = freeEntity && this._hass?.states?.[freeEntity]?.attributes?.cap_kwh;
        const capKwh = capAttr !== null && capAttr !== undefined ? Number(capAttr) : NaN;
        const cappedFreeKwh =
          Number.isFinite(capKwh) && capKwh > 0 ? Math.min(freeKwh, capKwh) : freeKwh;

        const purchasedInt = Math.round(purchasedVal);
        if (importKwh !== null && importKwh > 0) {
          const freeRatio = Math.max(0, Math.min(1, cappedFreeKwh / importKwh));
          freePct = Math.round(purchasedInt * freeRatio);
        } else if (consKwh !== null && consKwh > 0) {
          freePct = Math.max(0, Math.min(purchasedInt, Math.round((cappedFreeKwh / consKwh) * 100)));
        }
        if (freePct > 0) {
          adjustedPurchased = Math.max(0, purchasedInt - freePct);
        }
      }

      const items = [
        {
          entity: selfSuffEntity,
          label: cfg.self_sufficient_label || "Self-sufficient",
          fallbackLabel: "Self-sufficient",
          color: cfg.self_sufficient_color || COLORS.solar,
        },
      ];
      if (freePct > 0) {
        items.push({
          entity: freeEntity,
          label: cfg.free_energy_label || "Free energy",
          fallbackLabel: "Free energy",
          color: cfg.free_energy_color || COLORS.soc,
          valueOverride: freePct,
        });
      }
      items.push({
        entity: purchasedEntity,
        label: cfg.purchased_label || "Purchased",
        fallbackLabel: "Purchased",
        color: cfg.purchased_color || COLORS.grid,
        ...(adjustedPurchased !== undefined ? { valueOverride: adjustedPurchased } : {}),
      });
      return items;
    }
  }

  /* ------------------------------------------------------------------ *
   * Card 3: Daily Overview Grid (iSolarCloud style)
   * ------------------------------------------------------------------ */

  class SungrowDailyOverviewCard extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this._config = {};
      this._hass = null;
      this._lastSig = null;
    }

    static getStubConfig(hass) {
      return {
        title: "Overview",
        pv_entity: findEntity(hass, DEFAULT_ENTITIES.dailyPv, "_daily_pv_generation"),
        home_entity: findEntity(hass, DEFAULT_ENTITIES.dailyConsumption, "_daily_consumption"),
        discharge_entity: findEntity(
          hass,
          DEFAULT_ENTITIES.dailyDischarge,
          "_daily_battery_discharge"
        ),
        charge_entity: findEntity(hass, DEFAULT_ENTITIES.dailyCharge, "_daily_battery_charge"),
        import_entity: findEntity(hass, DEFAULT_ENTITIES.dailyImport, "_daily_import"),
        export_entity: findEntity(hass, DEFAULT_ENTITIES.dailyExport, "_daily_export"),
        aux_entity: findEntity(hass, DEFAULT_ENTITIES.batteryUsable, "_battery_usable_energy"),
        soc_entity: findEntity(hass, DEFAULT_ENTITIES.batterySoc, "_battery_soc"),
      };
    }

    static getConfigForm() {
      return {
        schema: [
          { name: "title", selector: { text: {} } },
          { name: "pv_entity", selector: { entity: { domain: "sensor" } } },
          { name: "home_entity", selector: { entity: { domain: "sensor" } } },
          { name: "discharge_entity", selector: { entity: { domain: "sensor" } } },
          { name: "charge_entity", selector: { entity: { domain: "sensor" } } },
          { name: "import_entity", selector: { entity: { domain: "sensor" } } },
          { name: "export_entity", selector: { entity: { domain: "sensor" } } },
          { name: "aux_entity", selector: { entity: { domain: "sensor" } } },
          { name: "aux_label", selector: { text: {} } },
          { name: "soc_entity", selector: { entity: { domain: "sensor" } } },
          { name: "consumption_tariff_entity", selector: { entity: { domain: "sensor" } } },
          { name: "consumption_tariff_label", selector: { text: {} } },
          { name: "feed_in_tariff_entity", selector: { entity: { domain: "sensor" } } },
          { name: "feed_in_tariff_label", selector: { text: {} } },
        ],
        computeLabel: (schema) => {
          const labels = {
            title: "Card title",
            pv_entity: "PV generation",
            home_entity: "Home usage",
            discharge_entity: "Battery discharge",
            charge_entity: "Battery charge",
            import_entity: "Energy purchase (import)",
            export_entity: "Feed-in (export)",
            aux_entity: "Bottom-left tile (e.g. Battery usable or EV)",
            aux_label: "Bottom-left label (optional)",
            soc_entity: "Battery SoC",
            consumption_tariff_entity: "Extra bottom-left tile (optional, e.g. net cost or tariff)",
            consumption_tariff_label: "Extra bottom-left label (optional)",
            feed_in_tariff_entity: "Extra bottom-right tile (optional, e.g. yesterday net or FiT)",
            feed_in_tariff_label: "Extra bottom-right label (optional)",
          };
          return labels[schema.name] || schema.name;
        },
      };
    }

    setConfig(config) {
      this._config = { ...config };
      this._lastSig = null;
      this._render();
    }

    set hass(hass) {
      this._hass = hass;
      const rows = this._getRows();
      const sig = rows
        .flatMap((r) => [r.left, r.right])
        .filter(Boolean)
        .map((t) => {
          const st = t.entity && hass?.states?.[t.entity];
          return `${t.entity}:${t.label}:${st?.state ?? ""}:${st?.last_updated ?? ""}`;
        })
        .join("|");
      if (sig !== this._lastSig) {
        this._lastSig = sig;
        this._render();
      }
    }

    getCardSize() {
      return 6;
    }

    getGridOptions() {
      return {
        rows: 6,
        columns: 6,
        min_rows: 4,
        min_columns: 4,
      };
    }

    _getRows() {
      const cfg = this._config;
      const rows = [
        {
          linked: false,
          left: {
            label: cfg.pv_label || "PV generation",
            entity:
              cfg.pv_entity ||
              findEntity(this._hass, DEFAULT_ENTITIES.dailyPv, "_daily_pv_generation"),
            color: COLORS.solar,
            fallbackUnit: "kWh",
          },
          right: {
            label: cfg.home_label || "Home usage",
            entity:
              cfg.home_entity ||
              findEntity(this._hass, DEFAULT_ENTITIES.dailyConsumption, "_daily_consumption"),
            color: COLORS.home,
            fallbackUnit: "kWh",
          },
        },
        {
          linked: true,
          left: {
            label: cfg.discharge_label || "Discharge",
            entity:
              cfg.discharge_entity ||
              findEntity(this._hass, DEFAULT_ENTITIES.dailyDischarge, "_daily_battery_discharge"),
            color: COLORS.battery,
            fallbackUnit: "kWh",
          },
          right: {
            label: cfg.charge_label || "Charge",
            entity:
              cfg.charge_entity ||
              findEntity(this._hass, DEFAULT_ENTITIES.dailyCharge, "_daily_battery_charge"),
            color: COLORS.soc,
            fallbackUnit: "kWh",
          },
        },
        {
          linked: true,
          left: {
            label: cfg.import_label || "Energy purchase",
            entity:
              cfg.import_entity ||
              findEntity(this._hass, DEFAULT_ENTITIES.dailyImport, "_daily_import"),
            color: COLORS.grid,
            fallbackUnit: "kWh",
          },
          right: {
            label: cfg.export_label || "Feed-in",
            entity:
              cfg.export_entity ||
              findEntity(this._hass, DEFAULT_ENTITIES.dailyExport, "_daily_export"),
            color: COLORS.gridExport,
            fallbackUnit: "kWh",
          },
        },
        {
          linked: false,
          left: {
            label: cfg.aux_label || "Battery usable",
            entity:
              cfg.aux_entity ||
              findEntity(this._hass, DEFAULT_ENTITIES.batteryUsable, "_battery_usable_energy"),
            color: COLORS.ev,
            fallbackUnit: "kWh",
          },
          right: {
            label: cfg.soc_label || "Battery SoC",
            entity:
              cfg.soc_entity ||
              findEntity(this._hass, DEFAULT_ENTITIES.batterySoc, "_battery_soc"),
            color: COLORS.soc,
            fallbackUnit: "%",
          },
        },
      ];

      const tariffInEntity = cfg.consumption_tariff_entity || "";
      const tariffOutEntity = cfg.feed_in_tariff_entity || "";

      if (tariffInEntity || tariffOutEntity) {
        rows.push({
          linked: false,
          left: tariffInEntity
            ? {
                label:
                  cfg.consumption_tariff_label ||
                  getFriendlyName(this._hass, tariffInEntity, "Consumption tariff"),
                entity: tariffInEntity,
                color: COLORS.tariffIn,
                fallbackUnit: "",
                decimals: 2,
              }
            : null,
          right: tariffOutEntity
            ? {
                label:
                  cfg.feed_in_tariff_label ||
                  getFriendlyName(this._hass, tariffOutEntity, "Feed-in tariff"),
                entity: tariffOutEntity,
                color: COLORS.tariffOut,
                fallbackUnit: "",
                decimals: 2,
              }
            : null,
        });
      }

      return rows;
    }

    _latestUpdatedText(rows) {
      if (!this._hass || !this._hass.states) return "";
      let latest = 0;
      for (const row of rows) {
        for (const tile of [row.left, row.right]) {
          const st = tile && tile.entity && this._hass.states[tile.entity];
          if (st?.last_updated) {
            const ts = Date.parse(st.last_updated);
            if (Number.isFinite(ts) && ts > latest) latest = ts;
          }
        }
      }
      if (!latest) return "";
      const dt = new Date(latest);
      const hh = String(dt.getHours()).padStart(2, "0");
      const mm = String(dt.getMinutes()).padStart(2, "0");
      return `Updated at ${hh}:${mm}`;
    }

    _renderTile(tile) {
      if (!tile) return "<div></div>";
      const val = getNumericState(this._hass, tile.entity);
      const unit = getUnit(this._hass, tile.entity, tile.fallbackUnit);
      const formatted =
        tile.decimals !== undefined
          ? val !== null && val !== undefined && Number.isFinite(val)
            ? val.toFixed(tile.decimals)
            : "--"
          : formatCompactValue(val, unit);
      const showUnit = formatted !== "--" && unit;

      return `
        <div class="tile" data-entity="${escapeHtml(tile.entity)}" role="button" tabindex="0">
          <div class="accent" style="background:${tile.color}"></div>
          <div class="tile-body">
            <div class="tile-label">${escapeHtml(tile.label)}</div>
            <div class="tile-value">
              <span class="val">${formatted}</span>${showUnit ? `<span class="unit">${escapeHtml(unit)}</span>` : ""}
            </div>
          </div>
        </div>
      `;
    }

    _render() {
      if (!this.shadowRoot) return;
      const title = this._config.title || "Overview";
      const rows = this._getRows();
      const updated = this._latestUpdatedText(rows);

      const rowsHtml = rows
        .map(
          (row) => `
          <div class="grid-row ${row.linked ? "linked" : ""}">
            ${this._renderTile(row.left)}
            ${row.linked ? '<div class="bridge" aria-hidden="true"></div>' : ""}
            ${this._renderTile(row.right)}
          </div>
        `
        )
        .join("");

      this.shadowRoot.innerHTML = `
        <style>
          :host {
            display: block;
          }
          ha-card {
            padding: 16px;
            box-sizing: border-box;
          }
          .title {
            font-size: 1.15rem;
            font-weight: 600;
            color: var(--primary-text-color);
            line-height: 1.3;
          }
          .subtitle {
            font-size: 0.8rem;
            color: var(--secondary-text-color);
            margin-top: 2px;
            margin-bottom: 12px;
            opacity: 0.8;
          }
          .grid {
            display: flex;
            flex-direction: column;
            gap: 10px;
          }
          .grid-row {
            display: grid;
            grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
            gap: 10px;
            position: relative;
          }
          .grid-row.linked {
            grid-template-columns: minmax(0, 1fr) 10px minmax(0, 1fr);
            gap: 0;
            align-items: center;
          }
          .bridge {
            height: 20px;
            border-top: 1px solid var(--divider-color, rgba(128, 128, 128, 0.25));
            border-bottom: 1px solid var(--divider-color, rgba(128, 128, 128, 0.25));
            background: var(--secondary-background-color, rgba(128, 128, 128, 0.06));
            margin: 0 -1px;
            z-index: 0;
          }
          .tile {
            display: flex;
            align-items: stretch;
            gap: 10px;
            padding: 11px 12px;
            border-radius: 12px;
            border: 1px solid var(--divider-color, rgba(128, 128, 128, 0.25));
            background: var(--secondary-background-color, rgba(128, 128, 128, 0.06));
            cursor: pointer;
            transition: border-color 0.15s ease, filter 0.15s ease;
            min-width: 0;
            position: relative;
            z-index: 1;
          }
          .tile:hover {
            border-color: var(--primary-color);
          }
          .accent {
            width: 4px;
            border-radius: 4px;
            flex: 0 0 4px;
            margin: 2px 0;
          }
          .tile-body {
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            gap: 6px;
            min-width: 0;
          }
          .tile-label {
            font-size: 0.85rem;
            color: var(--secondary-text-color);
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
          }
          .tile-value {
            display: flex;
            align-items: baseline;
            gap: 4px;
            line-height: 1.1;
          }
          .tile-value .val {
            font-size: 1.25rem;
            font-weight: 700;
            color: var(--primary-text-color);
            font-variant-numeric: tabular-nums;
          }
          .tile-value .unit {
            font-size: 0.8rem;
            font-weight: 500;
            color: var(--secondary-text-color);
          }
        </style>
        <ha-card>
          <div class="title">${escapeHtml(title)}</div>
          <div class="subtitle">${escapeHtml(updated || "\u00a0")}</div>
          <div class="grid">
            ${rowsHtml}
          </div>
        </ha-card>
      `;

      this.shadowRoot.querySelectorAll(".tile[data-entity]").forEach((node) => {
        const eid = node.getAttribute("data-entity");
        if (!eid) return;
        node.addEventListener("click", () => openMoreInfo(this, eid));
        node.addEventListener("keydown", (ev) => {
          if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            openMoreInfo(this, eid);
          }
        });
      });
    }
  }

  /* ------------------------------------------------------------------ *
   * Card 4: Energy Analysis (00:00-24:00 SVG Power Chart)
   * ------------------------------------------------------------------ */

  class SungrowEnergyAnalysisCard extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this._config = {};
      this._hass = null;
      this._hidden = new Set();
      this._history = {};
      this._lastFetch = 0;
      this._fetching = false;
      this._fetchTimer = null;
      this._hoverIdx = null;
      this._buckets = [];
    }

    static getStubConfig(hass) {
      const cfg = {
        title: "Energy analysis",
        solar_entity: findEntity(hass, DEFAULT_ENTITIES.pvPower, "_pv_dc_power"),
        home_entity: findEntity(
          hass,
          [DEFAULT_ENTITIES.loadPower, DEFAULT_ENTITIES.loadPowerFallback],
          "_load_power"
        ),
        grid_entity: findEntity(
          hass,
          [DEFAULT_ENTITIES.gridPower, DEFAULT_ENTITIES.gridPowerFallback],
          "_grid_active_power"
        ),
        battery_entity: findEntity(hass, DEFAULT_ENTITIES.batteryPower, "_battery_power"),
        show_soc: false,
      };
      const ev = findEntity(
        hass,
        [DEFAULT_ENTITIES.ac22Power, DEFAULT_ENTITIES.evPower],
        "_ev_charger_power"
      );
      if (hass?.states && ev in hass.states) {
        cfg.ev_entity = ev;
      }
      return cfg;
    }

    static getConfigForm() {
      return {
        schema: [
          { name: "title", selector: { text: {} } },
          { name: "solar_entity", selector: { entity: { domain: "sensor" } } },
          { name: "home_entity", selector: { entity: { domain: "sensor" } } },
          { name: "grid_entity", selector: { entity: { domain: "sensor" } } },
          { name: "battery_entity", selector: { entity: { domain: "sensor" } } },
          { name: "ev_entity", selector: { entity: { domain: "sensor" } } },
          { name: "soc_entity", selector: { entity: { domain: "sensor" } } },
          { name: "show_soc", selector: { boolean: {} } },
        ],
        computeLabel: (schema) => {
          const labels = {
            title: "Card title",
            solar_entity: "Solar power (W)",
            home_entity: "Home load power (W)",
            grid_entity: "Grid power (W, +import / -export)",
            battery_entity: "Battery power (W, +discharge / -charge)",
            ev_entity: "EV charger power (W, optional)",
            soc_entity: "Battery SoC (%, optional)",
            show_soc: "Overlay Battery SoC line",
          };
          return labels[schema.name] || schema.name;
        },
      };
    }

    connectedCallback() {
      this._startTimer();
    }

    disconnectedCallback() {
      if (this._fetchTimer) {
        clearInterval(this._fetchTimer);
        this._fetchTimer = null;
      }
    }

    _startTimer() {
      if (this._fetchTimer) clearInterval(this._fetchTimer);
      this._fetchTimer = setInterval(() => {
        this._fetchHistory(true);
      }, 60_000);
    }

    setConfig(config) {
      this._config = { ...config };
      this._lastFetch = 0;
      this._render();
      if (this._hass) this._fetchHistory(true);
    }

    set hass(hass) {
      const first = !this._hass;
      this._hass = hass;
      if (first || Date.now() - this._lastFetch > 60_000) {
        this._fetchHistory(false);
      }
    }

    getCardSize() {
      return 6;
    }

    getGridOptions() {
      return {
        rows: 6,
        columns: 12,
        min_rows: 4,
        min_columns: 6,
      };
    }

    _getSeries() {
      const cfg = this._config;
      const list = [
        {
          key: "solar",
          label: "Solar",
          entity:
            cfg.solar_entity || findEntity(this._hass, DEFAULT_ENTITIES.pvPower, "_pv_dc_power"),
          color: COLORS.solar,
          fill: true,
        },
        {
          key: "home",
          label: "Home",
          entity:
            cfg.home_entity ||
            findEntity(
              this._hass,
              [DEFAULT_ENTITIES.loadPower, DEFAULT_ENTITIES.loadPowerFallback],
              "_load_power"
            ),
          color: COLORS.home,
          fill: false,
        },
        {
          key: "grid",
          label: "Grid",
          entity:
            cfg.grid_entity ||
            findEntity(
              this._hass,
              [DEFAULT_ENTITIES.gridPower, DEFAULT_ENTITIES.gridPowerFallback],
              "_grid_active_power"
            ),
          color: COLORS.grid,
          fill: false,
        },
        {
          key: "battery",
          label: "Battery",
          entity:
            cfg.battery_entity ||
            findEntity(this._hass, DEFAULT_ENTITIES.batteryPower, "_battery_power"),
          color: COLORS.battery,
          fill: true,
        },
      ];

      const evEntity = cfg.ev_entity || "";
      if (evEntity) {
        list.push({
          key: "ev",
          label: "EV charger",
          entity: evEntity,
          color: COLORS.ev,
          fill: false,
        });
      }

      if (cfg.show_soc) {
        list.push({
          key: "soc",
          label: "SoC",
          entity:
            cfg.soc_entity || findEntity(this._hass, DEFAULT_ENTITIES.batterySoc, "_battery_soc"),
          color: COLORS.soc,
          isSoc: true,
          fill: false,
        });
      }

      return list.filter((s) => Boolean(s.entity));
    }

    async _fetchHistory(force) {
      if (!this._hass) return;
      if (!force && (this._fetching || Date.now() - this._lastFetch < 55_000)) return;

      const series = this._getSeries();
      const entityIds = series.map((s) => s.entity).filter(Boolean);
      if (entityIds.length === 0) return;

      const seq = (this._fetchSeq = (this._fetchSeq || 0) + 1);
      this._fetching = true;
      try {
        const now = new Date();
        const startOfDay = new Date(now.getFullYear(), now.getMonth(), now.getDate(), 0, 0, 0, 0);
        const res = await this._hass.callWS({
          type: "history/history_during_period",
          start_time: startOfDay.toISOString(),
          end_time: now.toISOString(),
          entity_ids: entityIds,
          minimal_response: true,
          no_attributes: true,
          significant_changes_only: false,
        });
        if (seq !== this._fetchSeq) return;

        const parsed = {};
        for (const s of series) {
          const eid = s.entity;
          const raw = res?.[eid] || [];
          const unit = String(
            this._hass?.states?.[eid]?.attributes?.unit_of_measurement || ""
          ).trim();
          const scale = !s.isSoc && unit.toLowerCase() === "kw" ? 1000 : 1;
          const sign =
            s.key === "grid" && eid === DEFAULT_ENTITIES.gridPowerFallback ? -1 : 1;
          const pts = [];
          for (const item of raw) {
            const val = Number(item.s);
            if (!Number.isFinite(val)) continue;
            // HA minimal_response uses epoch seconds in `lu`
            const ts = typeof item.lu === "number" ? item.lu * 1000 : Date.parse(item.lu);
            if (Number.isFinite(ts)) pts.push({ t: ts, v: val * scale * sign });
          }
          // Append live point
          const liveVal = getNumericState(this._hass, eid);
          if (liveVal !== null) {
            pts.push({ t: now.getTime(), v: liveVal * scale * sign });
          }
          parsed[eid] = pts;
        }
        this._history = parsed;
        this._lastFetch = Date.now();
      } catch (_err) {
        // Keep last rendered history on transient WS errors
      } finally {
        if (seq === this._fetchSeq) {
          this._fetching = false;
          this._render();
        }
      }
    }

    _buildBuckets(series) {
      const now = new Date();
      const startMs = new Date(now.getFullYear(), now.getMonth(), now.getDate(), 0, 0, 0, 0).getTime();
      const stepMs = 5 * 60 * 1000; // 5-minute buckets (288 per day)
      const nowBucket = Math.min(287, Math.floor((now.getTime() - startMs) / stepMs));
      const buckets = [];

      for (let i = 0; i <= nowBucket; i++) {
        buckets.push({ idx: i, t: startMs + i * stepMs, values: {} });
      }

      for (const s of series) {
        const pts = this._history[s.entity] || [];
        if (pts.length === 0) continue;
        let pIdx = 0;
        while (pIdx < pts.length && pts[pIdx].t < startMs) {
          pIdx++;
        }
        let lastVal = null;
        for (let b = 0; b <= nowBucket; b++) {
          const bEnd = startMs + (b + 1) * stepMs;
          let sum = 0;
          let count = 0;
          while (pIdx < pts.length && pts[pIdx].t < bEnd) {
            lastVal = pts[pIdx].v;
            sum += pts[pIdx].v;
            count++;
            pIdx++;
          }
          if (count > 0) {
            buckets[b].values[s.key] = sum / count;
          } else if (lastVal !== null) {
            buckets[b].values[s.key] = lastVal;
          }
        }
      }

      return buckets;
    }

    _niceStep(maxAbs) {
      if (maxAbs <= 1000) return 500;
      if (maxAbs <= 2500) return 1000;
      if (maxAbs <= 5000) return 2500;
      if (maxAbs <= 12000) return 5000;
      return 10000;
    }

    _render() {
      if (!this.shadowRoot) return;
      const title = this._config.title || "Energy analysis";
      const series = this._getSeries();
      const visiblePower = series.filter((s) => !s.isSoc && !this._hidden.has(s.key));
      const socSeries = series.find((s) => s.isSoc && !this._hidden.has(s.key));

      const buckets = this._buildBuckets(series);
      this._buckets = buckets;

      // Determine Y bounds across visible power series
      let maxVal = 0;
      let minVal = 0;
      for (const b of buckets) {
        for (const s of visiblePower) {
          const v = b.values[s.key];
          if (v !== undefined) {
            if (v > maxVal) maxVal = v;
            if (v < minVal) minVal = v;
          }
        }
      }

      const peak = Math.max(maxVal, Math.abs(minVal), 2000);
      const step = this._niceStep(peak);
      const yMax = Math.ceil(Math.max(maxVal, step) / step) * step;
      const yMin = minVal < -50 ? -Math.ceil(Math.abs(minVal) / step) * step : 0;

      // SVG geometry
      const width = 560;
      const height = 220;
      const padL = 48;
      const padR = socSeries ? 36 : 14;
      const padT = 22;
      const padB = 26;
      const plotW = width - padL - padR;
      const plotH = height - padT - padB;

      const xForBucket = (idx) => padL + (idx / 287) * plotW;
      const yForPower = (val) => {
        const range = yMax - yMin || 1;
        return padT + ((yMax - val) / range) * plotH;
      };
      const yForSoc = (pct) => padT + ((100 - Math.max(0, Math.min(100, pct))) / 100) * plotH;
      const zeroY = yForPower(0);

      // Gridlines & Y labels
      let gridSvg = "";
      for (let v = yMin; v <= yMax; v += step) {
        const y = yForPower(v);
        const isZero = v === 0;
        gridSvg += `<line x1="${padL}" y1="${y.toFixed(1)}" x2="${width - padR}" y2="${y.toFixed(1)}" class="${isZero ? "zero-line" : "grid-line"}" />`;
        gridSvg += `<text x="${padL - 8}" y="${(y + 3.5).toFixed(1)}" text-anchor="end" class="axis-label">${v}</text>`;
      }

      if (socSeries) {
        for (const p of [0, 50, 100]) {
          const y = yForSoc(p);
          gridSvg += `<text x="${width - padR + 6}" y="${(y + 3.5).toFixed(1)}" text-anchor="start" class="axis-label soc-axis">${p}%</text>`;
        }
      }

      // X axis ticks: 00:00, 06:00, 12:00, 18:00, 24:00
      const xTicks = [
        { label: "00:00", frac: 0 },
        { label: "06:00", frac: 0.25 },
        { label: "12:00", frac: 0.5 },
        { label: "18:00", frac: 0.75 },
        { label: "24:00", frac: 1 },
      ];
      let xAxisSvg = "";
      for (const t of xTicks) {
        const x = padL + t.frac * plotW;
        const anchor = t.frac === 0 ? "start" : t.frac === 1 ? "end" : "middle";
        xAxisSvg += `<text x="${x.toFixed(1)}" y="${height - 6}" text-anchor="${anchor}" class="axis-label">${t.label}</text>`;
      }

      // Series paths
      let pathsSvg = "";
      for (const s of visiblePower) {
        const pts = [];
        for (const b of buckets) {
          if (b.values[s.key] !== undefined) {
            pts.push({ x: xForBucket(b.idx), y: yForPower(b.values[s.key]) });
          }
        }
        if (pts.length < 2) continue;
        const lineD = pts
          .map((p, i) => `${i === 0 ? "M" : "L"}${p.x.toFixed(1)},${p.y.toFixed(1)}`)
          .join(" ");
        if (s.fill) {
          const areaD = `${lineD} L${pts[pts.length - 1].x.toFixed(1)},${zeroY.toFixed(1)} L${pts[0].x.toFixed(1)},${zeroY.toFixed(1)} Z`;
          pathsSvg += `<path d="${areaD}" fill="${s.color}" fill-opacity="0.14" stroke="none" />`;
        }
        pathsSvg += `<path d="${lineD}" fill="none" stroke="${s.color}" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" />`;
      }

      if (socSeries) {
        const pts = [];
        for (const b of buckets) {
          if (b.values[socSeries.key] !== undefined) {
            pts.push({ x: xForBucket(b.idx), y: yForSoc(b.values[socSeries.key]) });
          }
        }
        if (pts.length >= 2) {
          const lineD = pts
            .map((p, i) => `${i === 0 ? "M" : "L"}${p.x.toFixed(1)},${p.y.toFixed(1)}`)
            .join(" ");
          pathsSvg += `<path d="${lineD}" fill="none" stroke="${socSeries.color}" stroke-width="1.6" stroke-dasharray="4 3" stroke-linejoin="round" />`;
        }
      }

      const legendHtml = series
        .map((s) => {
          const hidden = this._hidden.has(s.key);
          return `
            <button type="button" class="legend-item ${hidden ? "off" : ""}" data-key="${s.key}">
              <span class="pill ${s.isSoc ? "dot" : ""}" style="background:${s.color}"></span>
              <span>${escapeHtml(s.label)}</span>
            </button>
          `;
        })
        .join("");

      this.shadowRoot.innerHTML = `
        <style>
          :host {
            display: block;
          }
          ha-card {
            padding: 16px;
            box-sizing: border-box;
          }
          .title {
            font-size: 1.15rem;
            font-weight: 600;
            color: var(--primary-text-color);
            margin-bottom: 10px;
          }
          .legend {
            display: flex;
            flex-wrap: wrap;
            gap: 6px 14px;
            margin-bottom: 8px;
          }
          .legend-item {
            display: inline-flex;
            align-items: center;
            gap: 6px;
            background: none;
            border: none;
            padding: 2px 0;
            font: inherit;
            font-size: 0.82rem;
            color: var(--secondary-text-color);
            cursor: pointer;
            transition: opacity 0.15s ease;
          }
          .legend-item.off {
            opacity: 0.35;
            text-decoration: line-through;
          }
          .pill {
            width: 4px;
            height: 12px;
            border-radius: 3px;
            display: inline-block;
          }
          .pill.dot {
            width: 8px;
            height: 8px;
            border-radius: 50%;
          }
          .chart-box {
            position: relative;
            width: 100%;
          }
          svg.chart {
            width: 100%;
            height: auto;
            display: block;
            touch-action: pan-y;
          }
          .grid-line {
            stroke: var(--divider-color, rgba(128, 128, 128, 0.2));
            stroke-width: 1;
          }
          .zero-line {
            stroke: var(--divider-color, rgba(128, 128, 128, 0.45));
            stroke-width: 1.2;
          }
          .axis-label {
            fill: var(--secondary-text-color);
            font-size: 10.5px;
            font-variant-numeric: tabular-nums;
          }
          .soc-axis {
            fill: ${COLORS.soc};
          }
          .unit-label {
            fill: var(--secondary-text-color);
            font-size: 11px;
            font-weight: 500;
          }
          .crosshair {
            stroke: var(--secondary-text-color);
            stroke-width: 1;
            stroke-dasharray: 3 3;
            opacity: 0.7;
            pointer-events: none;
          }
          .tooltip {
            position: absolute;
            top: 8px;
            right: 10px;
            background: var(--card-background-color, #1e1e1e);
            border: 1px solid var(--divider-color, rgba(128, 128, 128, 0.3));
            border-radius: 8px;
            padding: 6px 10px;
            font-size: 0.75rem;
            color: var(--primary-text-color);
            box-shadow: 0 2px 8px rgba(0, 0, 0, 0.22);
            pointer-events: none;
            display: none;
            min-width: 115px;
          }
          .tooltip.visible {
            display: block;
          }
          .tt-time {
            font-weight: 600;
            margin-bottom: 4px;
            color: var(--secondary-text-color);
          }
          .tt-row {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 10px;
            line-height: 1.45;
          }
          .tt-name {
            display: inline-flex;
            align-items: center;
            gap: 5px;
          }
          .tt-dot {
            width: 7px;
            height: 7px;
            border-radius: 50%;
          }
          .tt-val {
            font-weight: 600;
            font-variant-numeric: tabular-nums;
          }
        </style>
        <ha-card>
          <div class="title">${escapeHtml(title)}</div>
          <div class="legend">${legendHtml}</div>
          <div class="chart-box">
            <svg class="chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="${escapeHtml(title)}">
              <text x="${padL - 8}" y="13" text-anchor="end" class="unit-label">W</text>
              ${gridSvg}
              ${pathsSvg}
              ${xAxisSvg}
              <line class="crosshair" id="crosshair" x1="0" y1="${padT}" x2="0" y2="${height - padB}" visibility="hidden" />
              <rect id="hit" x="${padL}" y="${padT}" width="${plotW}" height="${plotH}" fill="transparent" />
            </svg>
            <div class="tooltip" id="tooltip"></div>
          </div>
        </ha-card>
      `;

      // Legend toggle handlers
      this.shadowRoot.querySelectorAll(".legend-item").forEach((btn) => {
        btn.addEventListener("click", () => {
          const key = btn.getAttribute("data-key");
          if (this._hidden.has(key)) this._hidden.delete(key);
          else this._hidden.add(key);
          this._render();
        });
      });

      // Hover / touch crosshair
      const hit = this.shadowRoot.getElementById("hit");
      const crosshair = this.shadowRoot.getElementById("crosshair");
      const tooltip = this.shadowRoot.getElementById("tooltip");
      if (hit && crosshair && tooltip) {
        const updateHover = (clientX) => {
          const rect = hit.getBoundingClientRect();
          if (rect.width <= 0 || this._buckets.length === 0) return;
          const frac = Math.max(0, Math.min(1, (clientX - rect.left) / rect.width));
          const bIdx = Math.min(this._buckets.length - 1, Math.round(frac * 287));
          const bucket = this._buckets[bIdx];
          if (!bucket) return;

          const svgX = xForBucket(bucket.idx);
          crosshair.setAttribute("x1", svgX.toFixed(1));
          crosshair.setAttribute("x2", svgX.toFixed(1));
          crosshair.setAttribute("visibility", "visible");

          const dt = new Date(bucket.t);
          const timeStr = `${String(dt.getHours()).padStart(2, "0")}:${String(dt.getMinutes()).padStart(2, "0")}`;
          const rows = series
            .filter((s) => !this._hidden.has(s.key) && bucket.values[s.key] !== undefined)
            .map((s) => {
              const v = bucket.values[s.key];
              const txt = s.isSoc ? `${Math.round(v)}%` : `${Math.round(v)} W`;
              return `<div class="tt-row"><span class="tt-name"><span class="tt-dot" style="background:${s.color}"></span>${escapeHtml(s.label)}</span><span class="tt-val">${txt}</span></div>`;
            })
            .join("");

          if (rows) {
            tooltip.innerHTML = `<div class="tt-time">${timeStr}</div>${rows}`;
            tooltip.classList.add("visible");
          } else {
            tooltip.classList.remove("visible");
          }
        };

        const clearHover = () => {
          crosshair.setAttribute("visibility", "hidden");
          tooltip.classList.remove("visible");
        };

        hit.addEventListener("pointermove", (ev) => updateHover(ev.clientX));
        hit.addEventListener("pointerdown", (ev) => updateHover(ev.clientX));
        hit.addEventListener("pointerleave", clearHover);
      }
    }
  }

  /* ------------------------------------------------------------------ *
   * Card 5: Live Power Flow (Animated SVG + Battery Status Footer)
   * ------------------------------------------------------------------ */

  class SungrowPowerFlowCard extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this._config = {};
      this._hass = null;
      this._lastSig = null;
    }

    static getStubConfig(hass) {
      return {
        title: "Live Power Flow",
        pv_entity: findEntity(hass, DEFAULT_ENTITIES.pvPower, "_pv_dc_power"),
        grid_entity: findEntity(
          hass,
          [DEFAULT_ENTITIES.gridPower, DEFAULT_ENTITIES.gridPowerFallback],
          "_grid_active_power"
        ),
        home_entity: findEntity(
          hass,
          [DEFAULT_ENTITIES.loadPower, DEFAULT_ENTITIES.loadPowerFallback],
          "_load_power"
        ),
        battery_entity: findOptionalEntity(hass, DEFAULT_ENTITIES.batteryPower, "_battery_power"),
        soc_entity: findOptionalEntity(hass, DEFAULT_ENTITIES.batterySoc, "_battery_soc"),
        battery_status_entity: findOptionalEntity(
          hass,
          DEFAULT_ENTITIES.batteryStatus,
          "_battery_status"
        ),
        time_to_full_entity: findOptionalEntity(
          hass,
          DEFAULT_ENTITIES.timeToFull,
          "_time_until_fully_charged"
        ),
        time_to_empty_entity: findOptionalEntity(
          hass,
          DEFAULT_ENTITIES.timeToEmpty,
          "_time_until_fully_discharged"
        ),
        usable_energy_entity: findOptionalEntity(
          hass,
          DEFAULT_ENTITIES.batteryUsable,
          "_battery_usable_energy"
        ),
      };
    }

    static getConfigForm() {
      return {
        schema: [
          { name: "title", selector: { text: {} } },
          { name: "pv_entity", selector: { entity: { domain: "sensor" } } },
          { name: "grid_entity", selector: { entity: { domain: "sensor" } } },
          { name: "home_entity", selector: { entity: { domain: "sensor" } } },
          { name: "battery_entity", selector: { entity: { domain: "sensor" } } },
          { name: "soc_entity", selector: { entity: { domain: "sensor" } } },
          { name: "battery_status_entity", selector: { entity: { domain: "sensor" } } },
          { name: "time_to_full_entity", selector: { entity: { domain: "sensor" } } },
          { name: "time_to_empty_entity", selector: { entity: { domain: "sensor" } } },
          { name: "usable_energy_entity", selector: { entity: { domain: "sensor" } } },
          { name: "ev_entity", selector: { entity: { domain: "sensor" } } },
          { name: "ev_soc_entity", selector: { entity: { domain: "sensor" } } },
          { name: "show_battery_footer", selector: { boolean: {} } },
        ],
        computeLabel: (schema) => {
          const labels = {
            title: "Card title",
            pv_entity: "Solar PV power",
            grid_entity: "Grid power (import/export)",
            home_entity: "Home load power",
            battery_entity: "Battery power",
            soc_entity: "Battery SoC (%)",
            battery_status_entity: "Battery status",
            time_to_full_entity: "Time until fully charged",
            time_to_empty_entity: "Time until fully discharged",
            usable_energy_entity: "Battery usable energy",
            ev_entity: "EV charger power (optional)",
            ev_soc_entity: "EV battery SoC (optional)",
            show_battery_footer: "Show battery status footer",
          };
          return labels[schema.name] || schema.name;
        },
      };
    }

    setConfig(config) {
      this._config = { show_battery_footer: true, ...config };
      this._lastSig = null;
      this._render();
    }

    _resolveEntities() {
      const cfg = this._config;
      return {
        pv: cfg.pv_entity || findEntity(this._hass, DEFAULT_ENTITIES.pvPower, "_pv_dc_power"),
        grid:
          cfg.grid_entity ||
          findEntity(
            this._hass,
            [DEFAULT_ENTITIES.gridPower, DEFAULT_ENTITIES.gridPowerFallback],
            "_grid_active_power"
          ),
        home:
          cfg.home_entity ||
          findEntity(
            this._hass,
            [DEFAULT_ENTITIES.loadPower, DEFAULT_ENTITIES.loadPowerFallback],
            "_load_power"
          ),
        battery:
          cfg.battery_entity ||
          findOptionalEntity(this._hass, DEFAULT_ENTITIES.batteryPower, "_battery_power"),
        soc:
          cfg.soc_entity ||
          findOptionalEntity(this._hass, DEFAULT_ENTITIES.batterySoc, "_battery_soc"),
        status:
          cfg.battery_status_entity ||
          findOptionalEntity(this._hass, DEFAULT_ENTITIES.batteryStatus, "_battery_status"),
        timeToFull:
          cfg.time_to_full_entity ||
          findOptionalEntity(
            this._hass,
            DEFAULT_ENTITIES.timeToFull,
            "_time_until_fully_charged"
          ),
        timeToEmpty:
          cfg.time_to_empty_entity ||
          findOptionalEntity(
            this._hass,
            DEFAULT_ENTITIES.timeToEmpty,
            "_time_until_fully_discharged"
          ),
        usable:
          cfg.usable_energy_entity ||
          findOptionalEntity(this._hass, DEFAULT_ENTITIES.batteryUsable, "_battery_usable_energy"),
        ev:
          cfg.ev_entity ||
          findOptionalEntity(
            this._hass,
            [DEFAULT_ENTITIES.ac22Power, DEFAULT_ENTITIES.evPower],
            "_ev_charger_power"
          ),
        evSoc: cfg.ev_soc_entity || "",
      };
    }

    set hass(hass) {
      this._hass = hass;
      const e = this._resolveEntities();
      const sig = Object.values(e)
        .map((id) => `${id}:${id && hass?.states?.[id] ? hass.states[id].state : ""}`)
        .join("|");
      if (sig !== this._lastSig) {
        this._lastSig = sig;
        this._render();
      }
    }

    getCardSize() {
      return 8;
    }

    getGridOptions() {
      return { rows: 8, columns: 9, min_rows: 7, min_columns: 7 };
    }

    _flowDuration(watts) {
      const abs = Math.abs(watts || 0);
      if (abs < 20) return 0;
      return Math.max(0.85, Math.min(3.2, 3.2 - (Math.min(abs, 8000) / 8000) * 2.35));
    }

    _flowPath(id, d, watts, color, reverse = false, dotCount = 1) {
      const dur = this._flowDuration(watts);
      const active = dur > 0;
      const baseLine = `<path id="${id}" d="${d}" fill="none" stroke="${active ? color : "var(--divider-color, rgba(128,128,128,0.35))"}" stroke-width="${active ? 2.5 : 1.5}" stroke-linecap="round" opacity="${active ? 0.9 : 0.45}" />`;
      if (!active) return baseLine;
      const keyPoints = reverse ? "1;0" : "0;1";
      const offsets = dotCount === 2 ? [0, 0.5] : [0];
      const dots = offsets
        .map(
          (offset) => `
          <circle r="4.2" fill="${color}">
            <animateMotion dur="${dur.toFixed(2)}s" begin="-${(dur * offset).toFixed(2)}s" repeatCount="indefinite" keyPoints="${keyPoints}" keyTimes="0;1" calcMode="linear">
              <mpath href="#${id}" />
            </animateMotion>
          </circle>`
        )
        .join("");
      return baseLine + dots;
    }

    _computeFlows({ pvW, gridImportW, gridExportW, battChargeW, battDischargeW, homeW, hasBattery }) {
      // DC-coupled hybrid inverter physics: PV DC charges the battery on the
      // shared DC bus first before inverting remaining PV to AC (Home / Grid).
      const pvToBatt =
        hasBattery && pvW > 20 && battChargeW > 20
          ? Math.min(pvW, battChargeW)
          : 0;
      const pvAfterBatt = Math.max(0, pvW - pvToBatt);
      const pvToGrid =
        gridExportW > 20 && pvAfterBatt > 20
          ? Math.min(pvAfterBatt, gridExportW)
          : 0;
      const pvToHome =
        homeW > 20 ? Math.min(Math.max(0, pvAfterBatt - pvToGrid), homeW) : 0;
      const battToGrid =
        hasBattery && gridExportW > 20 && battDischargeW > 20
          ? Math.min(battDischargeW, Math.max(0, gridExportW - pvToGrid))
          : 0;
      const battToHome = hasBattery
        ? Math.max(0, battDischargeW - battToGrid)
        : 0;
      const gridToBatt = hasBattery
        ? Math.min(gridImportW, Math.max(0, battChargeW - pvToBatt))
        : 0;
      const gridToHome = Math.max(0, gridImportW - gridToBatt);
      return {
        pvToHome,
        pvToBatt,
        pvToGrid,
        battToHome,
        battToGrid,
        gridToBatt,
        gridToHome,
      };
    }

    _renderProportionalRing(r, segments, fallbackColor) {
      const segs = segments.filter((s) => s.val >= 20);
      if (segs.length === 0) {
        return `<circle r="${r}" fill="var(--card-background-color, #1e1e1e)" stroke="${fallbackColor}" stroke-width="3" />`;
      }
      const circ = 2 * Math.PI * r;
      const segTotal = segs.reduce((acc, s) => acc + s.val, 0);
      let offset = 0;
      const arcs = segs
        .map((s) => {
          const len = (s.val / segTotal) * circ;
          const dashOffset = -offset;
          offset += len;
          return `<circle r="${r}" fill="none" stroke="${s.color}" stroke-width="3.2" stroke-dasharray="${len.toFixed(2)} ${(circ - len).toFixed(2)}" stroke-dashoffset="${dashOffset.toFixed(2)}" transform="rotate(-90)" />`;
        })
        .join("");
      return `<circle r="${r}" fill="var(--card-background-color, #1e1e1e)" />${arcs}`;
    }

    _render() {
      if (!this.shadowRoot) return;
      const title = this._config.title || "Live Power Flow";
      const e = this._resolveEntities();

      const rawPvW = getPowerWatts(this._hass, e.pv);
      const pvW = Math.max(0, rawPvW ?? 0);
      const rawGridW = getPowerWatts(this._hass, e.grid);
      // ihm_grid_active_power: + = import, - = export; mb_export_power: + = export
      const gridNetW =
        rawGridW === null
          ? 0
          : e.grid.endsWith("_export_power")
            ? -rawGridW
            : rawGridW;
      const gridImportW = Math.max(0, gridNetW);
      const gridExportW = Math.max(0, -gridNetW);
      const rawHomeW = getPowerWatts(this._hass, e.home);
      const homeW = Math.max(0, rawHomeW ?? 0);

      // Battery is optional: hide if entity is missing/unavailable (e.g. PV-only inverter)
      const rawBattW = e.battery ? getPowerWatts(this._hass, e.battery) : null;
      const soc = e.soc ? getNumericState(this._hass, e.soc) : null;
      const hasBattery = Boolean(
        (e.battery && rawBattW !== null) || (e.soc && soc !== null)
      );
      // mb_battery_power: + = discharging, - = charging
      const battW = hasBattery ? (rawBattW ?? 0) : 0;
      const battChargeW = Math.max(0, -battW);
      const battDischargeW = Math.max(0, battW);

      // EV is optional: hide if entity is missing/unavailable (e.g. no iHM or no EV charger)
      const rawEvW = e.ev ? getPowerWatts(this._hass, e.ev) : null;
      const hasEv = Boolean(e.ev && rawEvW !== null);
      const evW = hasEv ? Math.max(0, rawEvW) : 0;
      const evSoc = e.evSoc ? getNumericState(this._hass, e.evSoc) : null;

      const statusRaw = e.status && this._hass?.states?.[e.status]?.state;
      const batteryStatus =
        statusRaw && statusRaw !== "unknown" && statusRaw !== "unavailable"
          ? statusRaw
          : battW < -50
            ? "Charging"
            : battW > 50
              ? "Discharging"
              : "Idle";

      const formatDuration = (entityId) => {
        if (!entityId) return null;
        const st = this._hass?.states?.[entityId];
        if (!st || !st.state || st.state === "unknown" || st.state === "unavailable") {
          return null;
        }
        const num = Number(st.state);
        if (Number.isFinite(num) && num >= 0) {
          const unit = st.attributes?.unit_of_measurement || "min";
          let mins = num;
          if (unit === "h") mins = num * 60;
          else if (unit === "s") mins = num / 60;
          else if (unit === "d") mins = num * 1440;
          const total = Math.max(0, Math.round(mins));
          const hours = Math.floor(total / 60);
          const rest = total % 60;
          return `${hours}h ${rest}m`;
        }
        return st.state;
      };

      const tFull = formatDuration(e.timeToFull);
      const tEmpty = formatDuration(e.timeToEmpty);
      const usableVal = e.usable ? getNumericState(this._hass, e.usable) : null;

      let footerMetricLabel = "Usable";
      let footerMetricValue = usableVal !== null ? `${usableVal.toFixed(1)} kWh` : "--";
      let footerMetricEntity = e.usable;
      if (batteryStatus === "Charging" && tFull) {
        footerMetricLabel = "Full in";
        footerMetricValue = tFull;
        footerMetricEntity = e.timeToFull;
      } else if (batteryStatus === "Discharging" && tEmpty) {
        footerMetricLabel = "Empty in";
        footerMetricValue = tEmpty;
        footerMetricEntity = e.timeToEmpty;
      }

      const gridLabel =
        gridImportW > 20 ? "Import" : gridExportW > 20 ? "Export" : "Grid";
      const gridColor =
        gridImportW > 20
          ? COLORS.grid
          : gridExportW > 20
            ? COLORS.gridExport
            : COLORS.inactive;
      const gridArrow =
        gridExportW > 20 ? "←\u2009" : gridImportW > 20 ? "→\u2009" : "";
      const gridValText =
        rawGridW !== null ? `${gridArrow}${formatPower(Math.abs(gridNetW))}` : "--";
      const solarColor = pvW > 0 ? COLORS.solar : COLORS.inactive;
      const battLabel =
        battChargeW > 20 ? "Charging" : battDischargeW > 20 ? "Discharging" : "Battery";
      const battColor =
        battDischargeW > 20
          ? COLORS.battery
          : battChargeW > 20
            ? COLORS.soc
            : COLORS.inactive;
      const battArrow =
        battDischargeW > 20 ? "↑\u2009" : battChargeW > 20 ? "↓\u2009" : "";
      const battValText =
        rawBattW !== null ? `${battArrow}${formatPower(Math.abs(battW))}` : "--";
      const evColor = evW > 20 ? COLORS.ev : COLORS.inactive;

      const flows = this._computeFlows({
        pvW,
        gridImportW,
        gridExportW,
        battChargeW,
        battDischargeW,
        homeW,
        hasBattery,
      });

      // Tight SVG layout: viewBox 360 x 344 (or 360 x 246 without battery), r = 44
      const R = 44;
      const vbHeight = hasBattery ? 344 : 246;
      const paths = [
        // Solar (180,64) -> Grid (54,178)
        this._flowPath("p-pv-grid", "M 168 106 C 168 162 160 170 97 170", flows.pvToGrid, COLORS.solar, false, 1),
        // Solar (180,64) -> Home (306,178)
        this._flowPath("p-pv-home", "M 192 106 C 192 162 200 170 263 170", flows.pvToHome, COLORS.solar, false, 1),
        // Grid (54,178) -> Home (306,178)
        this._flowPath("p-grid-home", "M 98 178 L 262 178", flows.gridToHome, COLORS.grid, false, 1),
      ];
      if (hasBattery) {
        // Solar (180,64) -> Battery (180,282)
        paths.push(
          this._flowPath("p-pv-batt", "M 180 108 L 180 238", flows.pvToBatt, COLORS.solar, false, 1)
        );
        // Grid (54,178) <-> Battery (180,282): forward = Grid->Batt (blue), reverse = Batt->Grid (green)
        const gbReverse = flows.battToGrid > 20 && flows.gridToBatt < 20;
        const gbWatts = gbReverse ? flows.battToGrid : flows.gridToBatt;
        const gbColor = gbReverse ? COLORS.battery : COLORS.grid;
        paths.push(
          this._flowPath("p-grid-batt", "M 97 186 C 160 186 168 194 168 240", gbWatts, gbColor, gbReverse, 1)
        );
        // Battery (180,282) -> Home (306,178)
        paths.push(
          this._flowPath("p-batt-home", "M 192 240 C 192 194 200 186 263 186", flows.battToHome, COLORS.battery, false, 1)
        );
      }
      if (hasEv) {
        // Home (306,178) -> EV (306,64)
        paths.push(
          this._flowPath("p-home-ev", "M 306 134 L 306 108", evW, COLORS.ev, false, 1)
        );
      }

      const ICONS = {
        solar:
          "M12,7A5,5 0 0,1 17,12A5,5 0 0,1 12,17A5,5 0 0,1 7,12A5,5 0 0,1 12,7M12,9A3,3 0 0,0 9,12A3,3 0 0,0 12,15A3,3 0 0,0 15,12A3,3 0 0,0 12,9M12,2L14.39,5.42C13.65,5.15 12.84,5 12,5C11.16,5 10.35,5.15 9.61,5.42L12,2M3.34,7L7.5,6.65C6.9,7.16 6.36,7.78 5.94,8.5C5.5,9.24 5.25,10 5.11,10.79L3.34,7M3.36,17L5.12,13.23C5.26,14 5.53,14.78 5.95,15.5C6.37,16.24 6.91,16.86 7.5,17.37L3.36,17M20.65,7L18.88,10.77C18.74,10 18.47,9.23 18.05,8.5C17.63,7.78 17.1,7.15 16.5,6.64L20.65,7M20.64,17L16.5,17.36C17.09,16.85 17.62,16.22 18.04,15.5C18.46,14.77 18.73,14 18.87,13.21L20.64,17M12,22L9.59,18.56C10.33,18.83 11.14,19 12,19C12.82,19 13.63,18.83 14.37,18.56L12,22Z",
        grid:
          "M8.28,5.45L6.5,4.55L7.76,2H16.23L17.5,4.55L15.72,5.44L15,4H9L8.28,5.45M18.62,8H14.09L13.3,5H10.7L9.91,8H5.38L4.1,10.55L5.89,11.44L6.62,10H9.38L8.11,15H5.5V17H7.6L6.06,22H8.15L9.14,18.75L12,20.75L14.86,18.75L15.85,22H17.94L16.4,17H18.5V15H15.89L14.62,10H17.38L18.11,11.45L19.9,10.55L18.62,8M12,18.3L9.82,16.78L10.35,15H13.65L14.18,16.78L12,18.3M10.95,13L11.45,10H12.55L13.05,13H10.95Z",
        home: "M10,20V14H14V20H19V12H22L12,3L2,12H5V20H10Z",
        battery:
          "M16.67,4H15V2H9V4H7.33A1.33,1.33 0 0,0 6,5.33V20.67C6,21.4 6.6,22 7.33,22H16.67A1.33,1.33 0 0,0 18,20.67V5.33C18,4.6 17.4,4 16.67,4M16,13H8V6H16V13Z",
        ev: "M18.92,2C18.72,1.42 18.16,1 17.5,1H6.5C5.84,1 5.29,1.42 5.08,2L3,8V16C3,16.55 3.45,17 4,17H5C5.55,17 6,16.55 6,16V15H18V16C18,16.55 18.45,17 19,17H20C20.55,17 21,16.55 21,16V8L18.92,2M6.5,12C5.67,12 5,11.33 5,10.5C5,9.67 5.67,9 6.5,9C7.33,9 8,9.67 8,10.5C8,11.33 7.33,12 6.5,12M17.5,12C16.67,12 16,11.33 16,10.5C16,9.67 16.67,9 17.5,9C18.33,9 19,9.67 19,10.5C19,11.33 18.33,12 17.5,12M5,7L6.5,2.5H17.5L19,7H5M7,20H11V18L17,21H13V23L7,20Z",
      };

      const batteryIconMarkup = (color) => {
        const pct = soc !== null ? Math.max(0, Math.min(100, soc)) : 0;
        const fillH = (pct / 100) * 13.2;
        const fillY = 19.6 - fillH;
        const fillRect =
          soc !== null && fillH > 0.2
            ? `<rect x="8.4" y="${fillY.toFixed(1)}" width="7.2" height="${fillH.toFixed(1)}" rx="0.6" fill="${color}" />`
            : "";
        return `
          <rect x="9" y="2" width="6" height="2" rx="0.6" fill="${color}" />
          <rect x="6.8" y="4.8" width="10.4" height="16.4" rx="1.6" fill="none" stroke="${color}" stroke-width="1.6" />
          ${fillRect}
        `;
      };

      const node = (
        x,
        y,
        color,
        label,
        valText,
        subText,
        entityId,
        iconKey,
        labelAbove = false,
        customRing = "",
        subAbove = false
      ) => {
        const hasSub = Boolean(subText);
        const iconScale = hasSub && subAbove ? 0.85 : 0.95;
        const iconX = (-12 * iconScale).toFixed(1);
        const iconY = hasSub ? (subAbove ? -18 : -30) : -26;
        const valY = hasSub ? (subAbove ? 21 : 12) : 17;
        const subY = subAbove ? -24 : 27;
        const labelY = labelAbove ? -51 : 59;
        const ring =
          customRing ||
          `<circle r="${R}" fill="var(--card-background-color, #1e1e1e)" stroke="${color}" stroke-width="3" />`;
        const iconSvg =
          iconKey === "battery"
            ? batteryIconMarkup(color)
            : `<path d="${ICONS[iconKey]}" fill="${color}" />`;
        return `
          <g class="node" data-entity="${escapeHtml(entityId)}" transform="translate(${x}, ${y})">
            <text y="${labelY}" text-anchor="middle" class="n-lbl">${escapeHtml(label)}</text>
            ${ring}
            ${hasSub && subAbove ? `<text y="${subY}" text-anchor="middle" class="n-sub">${escapeHtml(subText)}</text>` : ""}
            <g transform="translate(${iconX}, ${iconY}) scale(${iconScale})">
              ${iconSvg}
            </g>
            <text y="${valY}" text-anchor="middle" class="n-val" fill="${color}">${escapeHtml(valText)}</text>
            ${hasSub && !subAbove ? `<text y="${subY}" text-anchor="middle" class="n-sub">${escapeHtml(subText)}</text>` : ""}
          </g>
        `;
      };

      const showFooter = this._config.show_battery_footer !== false && hasBattery;
      const footerHtml = showFooter
        ? `
          <div class="footer">
            <div class="f-item" data-entity="${escapeHtml(e.soc)}">
              <span class="f-dot" style="background:${COLORS.soc}"></span>
              <span class="f-lbl">SoC</span>
              <span class="f-val">${soc !== null ? `${Math.round(soc)}%` : "--"}</span>
            </div>
            <div class="f-item" data-entity="${escapeHtml(e.status)}">
              <span class="f-dot" style="background:${battColor}"></span>
              <span class="f-lbl">Status</span>
              <span class="f-val">${escapeHtml(batteryStatus)}</span>
            </div>
            <div class="f-item" data-entity="${escapeHtml(footerMetricEntity)}">
              <span class="f-dot" style="background:${COLORS.soc}"></span>
              <span class="f-lbl">${escapeHtml(footerMetricLabel)}</span>
              <span class="f-val">${escapeHtml(footerMetricValue)}</span>
            </div>
          </div>
        `
        : "";

      const acSourceSegs = [
        { val: flows.pvToHome, color: COLORS.solar },
        { val: flows.battToHome, color: COLORS.battery },
        { val: flows.gridToHome, color: COLORS.grid },
      ];
      const homeRing = this._renderProportionalRing(R, acSourceSegs, COLORS.home);
      const evRing =
        evW > 20
          ? this._renderProportionalRing(R, acSourceSegs, COLORS.ev)
          : "";
      const battRing =
        battChargeW > 20
          ? this._renderProportionalRing(
              R,
              [
                { val: flows.pvToBatt, color: COLORS.solar },
                { val: flows.gridToBatt, color: COLORS.grid },
              ],
              COLORS.soc
            )
          : "";

      this.shadowRoot.innerHTML = `
        <style>
          :host { display: block; height: 100%; }
          ha-card {
            height: 100%;
            box-sizing: border-box;
            padding: 12px 14px 10px;
            display: flex;
            flex-direction: column;
            gap: 6px;
          }
          .title {
            flex-shrink: 0;
            font-size: 1.05rem;
            font-weight: 500;
            color: var(--primary-text-color);
          }
          .flow-wrap {
            flex: 1 1 auto;
            min-height: 0;
            overflow: hidden;
            display: flex;
            align-items: center;
            justify-content: center;
          }
          svg.flow {
            width: 100%;
            height: 100%;
            max-width: 100%;
            max-height: 100%;
            display: block;
          }
          .node { cursor: pointer; }
          .node:hover circle { filter: brightness(1.08); }
          .n-val { font-size: 13.5px; font-weight: 700; font-variant-numeric: tabular-nums; }
          .n-lbl { font-size: 11.5px; font-weight: 500; fill: var(--secondary-text-color); }
          .n-sub { font-size: 10.5px; font-weight: 600; fill: var(--secondary-text-color); opacity: 0.92; }
          .footer {
            flex-shrink: 0;
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 6px;
            padding-top: 8px;
            border-top: 1px solid var(--divider-color, rgba(128,128,128,0.2));
          }
          .f-item {
            display: flex;
            flex-direction: column;
            align-items: center;
            gap: 2px;
            cursor: pointer;
            padding: 3px 2px;
            border-radius: 6px;
            min-width: 0;
          }
          .f-item:hover { background: var(--secondary-background-color, rgba(128,128,128,0.1)); }
          .f-dot { width: 7px; height: 7px; border-radius: 50%; flex-shrink: 0; }
          .f-lbl { font-size: 0.72rem; color: var(--secondary-text-color); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 100%; }
          .f-val { font-size: clamp(0.76rem, 2.6vw, 0.92rem); font-weight: 600; color: var(--primary-text-color); font-variant-numeric: tabular-nums; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 100%; }
        </style>
        <ha-card>
          <div class="title">${escapeHtml(title)}</div>
          <div class="flow-wrap">
            <svg class="flow" viewBox="0 0 360 ${vbHeight}" preserveAspectRatio="xMidYMid meet" role="img" aria-label="${escapeHtml(title)}">
              ${paths.join("")}
              ${node(180, 64, solarColor, "Solar", rawPvW !== null ? formatPower(pvW) : "--", "", e.pv, "solar", true)}
              ${node(54, 178, gridColor, gridLabel, gridValText, "", e.grid, "grid", false)}
              ${node(306, 178, COLORS.home, "Home", rawHomeW !== null ? formatPower(homeW) : "--", "", e.home, "home", false, homeRing)}
              ${hasBattery ? node(180, 282, battColor, battLabel, battValText, soc !== null ? `${Math.round(soc)}%` : "", e.battery, "battery", false, battRing) : ""}
              ${hasEv ? node(306, 64, evColor, "EV", formatPower(evW), evSoc !== null ? `${Math.round(evSoc)}%` : "", e.ev, "ev", true, evRing, true) : ""}
            </svg>
          </div>
          ${footerHtml}
        </ha-card>
      `;

      this.shadowRoot.querySelectorAll("[data-entity]").forEach((el) => {
        el.addEventListener("click", () => openMoreInfo(this, el.getAttribute("data-entity")));
      });
    }
  }

  /* ------------------------------------------------------------------ *
   * Card 6: Energy Bar Chart (Day / Week / Month stacked recorder stats)
   * ------------------------------------------------------------------ */

  class SungrowEnergyBarCard extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this._config = {};
      this._hass = null;
      this._range = "day"; // day | week | month
      this._stats = null;
      this._fetching = false;
      this._lastFetch = 0;
      this._hidden = new Set();
    }

    static getStubConfig(hass) {
      return {
        title: "Energy Breakdown",
        default_range: "day",
        show_summary: true,
        pv_entity: findEntity(hass, DEFAULT_ENTITIES.totalPv, "_total_pv_generation"),
        discharge_entity: findEntity(
          hass,
          DEFAULT_ENTITIES.totalDischarge,
          "_total_battery_discharge"
        ),
        charge_entity: findEntity(
          hass,
          DEFAULT_ENTITIES.totalCharge,
          "_total_battery_charge_cumulative"
        ),
        import_entity: findEntity(
          hass,
          [DEFAULT_ENTITIES.totalImport, DEFAULT_ENTITIES.totalImportFallback],
          "_grid_import_safe"
        ),
        export_entity: findEntity(
          hass,
          [DEFAULT_ENTITIES.totalExport, DEFAULT_ENTITIES.totalExportFallback],
          "_grid_export_safe"
        ),
        ev_entity: findOptionalEntity(
          hass,
          [DEFAULT_ENTITIES.ac22TotalEnergy, DEFAULT_ENTITIES.totalEvCharge],
          "_total_ev_charge_energy"
        ),
      };
    }

    static getConfigForm() {
      return {
        schema: [
          { name: "title", selector: { text: {} } },
          {
            name: "default_range",
            selector: {
              select: {
                mode: "dropdown",
                options: [
                  { value: "day", label: "Day (hourly)" },
                  { value: "week", label: "Week (7 days)" },
                  { value: "month", label: "Month (30 days)" },
                  { value: "year", label: "Year (monthly)" },
                ],
              },
            },
          },
          { name: "show_summary", selector: { boolean: {} } },
          { name: "pv_entity", selector: { entity: { domain: "sensor" } } },
          { name: "discharge_entity", selector: { entity: { domain: "sensor" } } },
          { name: "import_entity", selector: { entity: { domain: "sensor" } } },
          { name: "charge_entity", selector: { entity: { domain: "sensor" } } },
          { name: "export_entity", selector: { entity: { domain: "sensor" } } },
          { name: "ev_entity", selector: { entity: { domain: "sensor" } } },
          { name: "cost_entity", selector: { entity: { domain: "sensor" } } },
          { name: "credit_entity", selector: { entity: { domain: "sensor" } } },
        ],
        computeLabel: (schema) => {
          const labels = {
            title: "Card title",
            default_range: "Default time range",
            show_summary: "Show summary pills (kWh + net cost)",
            pv_entity: "Total PV generation (kWh)",
            discharge_entity: "Total battery discharge (kWh)",
            import_entity: "Grid import total (kWh)",
            charge_entity: "Total battery charge (kWh)",
            export_entity: "Grid export total (kWh)",
            ev_entity: "EV charge energy total (kWh, optional)",
            cost_entity: "Total electricity cost (optional)",
            credit_entity: "Total export credit (optional)",
          };
          return labels[schema.name] || schema.name;
        },
      };
    }

    setConfig(config) {
      this._config = { default_range: "day", show_summary: true, ...config };
      this._range = this._config.default_range || "day";
      this._stats = null;
      this._lastFetch = 0;
      this._render();
      if (this._hass) this._fetchStats(true);
    }

    set hass(hass) {
      const first = !this._hass;
      this._hass = hass;
      if (first || Date.now() - this._lastFetch > 60_000) {
        this._fetchStats(first);
      } else if (
        this._range === "day" &&
        !this._config.cost_entity &&
        !this._config.credit_entity
      ) {
        const dailyNetEntity = findOptionalEntity(
          hass,
          DEFAULT_ENTITIES.dailyNetCost,
          "_daily_net_cost"
        );
        const liveSig =
          dailyNetEntity && hass?.states?.[dailyNetEntity]
            ? hass.states[dailyNetEntity].state
            : "";
        if (liveSig !== this._lastLiveNetSig) {
          this._lastLiveNetSig = liveSig;
          this._render();
        }
      }
    }

    getCardSize() {
      return 6;
    }

    getGridOptions() {
      return { rows: 6, columns: 12, min_rows: 5, min_columns: 6 };
    }

    _getSeries() {
      const cfg = this._config;
      const raw = [
        {
          key: "solar",
          label: "Solar",
          sign: 1,
          color: COLORS.solar,
          entity:
            cfg.pv_entity ||
            findOptionalEntity(this._hass, DEFAULT_ENTITIES.totalPv, "_total_pv_generation"),
        },
        {
          key: "discharge",
          label: "Batt discharge",
          sign: 1,
          color: COLORS.battery,
          entity:
            cfg.discharge_entity ||
            findOptionalEntity(
              this._hass,
              DEFAULT_ENTITIES.totalDischarge,
              "_total_battery_discharge"
            ),
        },
        {
          key: "import",
          label: "Grid import",
          sign: 1,
          color: COLORS.grid,
          entity:
            cfg.import_entity ||
            findOptionalEntity(
              this._hass,
              [DEFAULT_ENTITIES.totalImport, DEFAULT_ENTITIES.totalImportFallback],
              "_grid_import_safe"
            ),
        },
        {
          key: "charge",
          label: "Batt charge",
          sign: -1,
          color: COLORS.soc,
          entity:
            cfg.charge_entity ||
            findOptionalEntity(
              this._hass,
              DEFAULT_ENTITIES.totalCharge,
              "_total_battery_charge_cumulative"
            ),
        },
        {
          key: "export",
          label: "Grid export",
          sign: -1,
          color: COLORS.gridExport,
          entity:
            cfg.export_entity ||
            findOptionalEntity(
              this._hass,
              [DEFAULT_ENTITIES.totalExport, DEFAULT_ENTITIES.totalExportFallback],
              "_grid_export_safe"
            ),
        },
        {
          key: "ev",
          label: "EV charge",
          sign: -1,
          color: COLORS.ev,
          entity:
            cfg.ev_entity ||
            findOptionalEntity(
              this._hass,
              [DEFAULT_ENTITIES.ac22TotalEnergy, DEFAULT_ENTITIES.totalEvCharge],
              "_total_ev_charge_energy"
            ),
        },
      ];
      return raw.filter((s) => Boolean(s.entity));
    }

    _getCostEntities() {
      const cfg = this._config;
      return {
        cost:
          cfg.cost_entity ||
          findOptionalEntity(
            this._hass,
            DEFAULT_ENTITIES.totalCost,
            "_total_electricity_cost"
          ),
        credit:
          cfg.credit_entity ||
          findOptionalEntity(
            this._hass,
            DEFAULT_ENTITIES.totalCredit,
            "_total_export_credit"
          ),
      };
    }

    async _fetchStats(force) {
      if (!this._hass) return;
      if (!force && (this._fetching || Date.now() - this._lastFetch < 55_000)) return;
      const series = this._getSeries();
      const costIds = this._getCostEntities();
      const statisticIds = [
        ...series.map((s) => s.entity),
        costIds.cost,
        costIds.credit,
      ].filter(Boolean);
      if (statisticIds.length === 0) {
        this._stats = {};
        this._render();
        return;
      }

      const seq = (this._fetchSeq = (this._fetchSeq || 0) + 1);
      this._fetching = true;
      try {
        const now = new Date();
        let start;
        let period = "hour";
        if (this._range === "day") {
          start = new Date(now.getFullYear(), now.getMonth(), now.getDate(), 0, 0, 0, 0);
          period = "hour";
        } else if (this._range === "week") {
          start = new Date(now.getFullYear(), now.getMonth(), now.getDate() - 6, 0, 0, 0, 0);
          period = "day";
        } else if (this._range === "month") {
          start = new Date(now.getFullYear(), now.getMonth(), now.getDate() - 29, 0, 0, 0, 0);
          period = "day";
        } else {
          start = new Date(now.getFullYear(), 0, 1, 0, 0, 0, 0);
          period = "month";
        }
        const res = await this._hass.callWS({
          type: "recorder/statistics_during_period",
          start_time: start.toISOString(),
          end_time: now.toISOString(),
          statistic_ids: statisticIds,
          period,
          types: ["change"],
        });
        if (seq !== this._fetchSeq) return;
        this._stats = res || {};
        this._lastFetch = Date.now();
      } catch (_err) {
        if (seq === this._fetchSeq) {
          this._stats = this._stats || {};
        }
      } finally {
        if (seq === this._fetchSeq) {
          this._fetching = false;
          this._render();
        }
      }
    }

    _buildBuckets(series) {
      const now = new Date();
      const yr = now.getFullYear();
      const buckets = [];
      if (this._range === "day") {
        for (let h = 0; h < 24; h++) {
          const dt = new Date(yr, now.getMonth(), now.getDate(), h, 0, 0, 0);
          const nextDt = new Date(yr, now.getMonth(), now.getDate(), h + 1, 0, 0, 0);
          buckets.push({
            ts: dt.getTime(),
            endTs: nextDt.getTime(),
            label: `${String(h).padStart(2, "0")}:00`,
            short: h % 4 === 0 ? `${String(h).padStart(2, "0")}` : "",
            values: {},
          });
        }
      } else if (this._range === "year") {
        for (let m = 0; m < 12; m++) {
          const dt = new Date(yr, m, 1, 0, 0, 0, 0);
          const nextDt = new Date(yr, m + 1, 1, 0, 0, 0, 0);
          const mon = dt.toLocaleDateString(undefined, { month: "short" });
          buckets.push({
            ts: dt.getTime(),
            endTs: nextDt.getTime(),
            month: m,
            label: `${mon} ${yr}`,
            short: m % 2 === 0 ? mon : "",
            values: {},
          });
        }
      } else {
        const days = this._range === "week" ? 7 : 30;
        const start = new Date(yr, now.getMonth(), now.getDate() - (days - 1), 0, 0, 0, 0);
        for (let d = 0; d < days; d++) {
          const dt = new Date(start.getFullYear(), start.getMonth(), start.getDate() + d);
          const nextDt = new Date(start.getFullYear(), start.getMonth(), start.getDate() + d + 1);
          const label = `${dt.getDate()}/${dt.getMonth() + 1}`;
          const short = days === 7 ? dt.toLocaleDateString(undefined, { weekday: "short" }) : d % 5 === 0 ? label : "";
          buckets.push({ ts: dt.getTime(), endTs: nextDt.getTime(), label, short, values: {} });
        }
      }

      const stats = this._stats || {};
      for (const s of series) {
        const rows = stats[s.entity] || [];
        const unit = String(
          this._hass?.states?.[s.entity]?.attributes?.unit_of_measurement || ""
        )
          .trim()
          .toLowerCase();
        const scale = unit === "wh" ? 0.001 : unit === "mwh" ? 1000 : 1;
        for (const r of rows) {
          const ch = Number(r.change);
          if (!Number.isFinite(ch) || ch <= 0) continue;
          const rTs = typeof r.start === "number" ? r.start : Date.parse(r.start);
          let idx = -1;
          if (this._range === "year") {
            const rDate = new Date(rTs);
            if (rDate.getFullYear() === yr) idx = rDate.getMonth();
          } else {
            idx = buckets.findIndex((b) => rTs >= b.ts && rTs < b.endTs);
          }
          if (idx >= 0 && idx < buckets.length) {
            buckets[idx].values[s.key] = (buckets[idx].values[s.key] || 0) + ch * scale;
          }
        }
      }
      return buckets;
    }

    _sumStatChange(entityId) {
      if (!entityId || !this._stats || !this._stats[entityId]) return null;
      let sum = 0;
      let any = false;
      for (const r of this._stats[entityId]) {
        const ch = Number(r.change);
        if (Number.isFinite(ch)) {
          sum += ch;
          any = true;
        }
      }
      return any ? sum : null;
    }

    _render() {
      if (!this.shadowRoot) return;
      const title = this._config.title || "Energy Breakdown";
      const series = this._getSeries();
      const buckets = this._buildBuckets(series);

      let maxPos = 1;
      let maxNeg = 1;
      for (const b of buckets) {
        let pos = 0;
        let neg = 0;
        for (const s of series) {
          if (this._hidden.has(s.key)) continue;
          const v = b.values[s.key] || 0;
          if (s.sign > 0) pos += v;
          else neg += v;
        }
        if (pos > maxPos) maxPos = pos;
        if (neg > maxNeg) maxNeg = neg;
      }

      const width = 560;
      const height = 210;
      const padL = 38;
      const padR = 12;
      const padT = 14;
      const padB = 26;
      const plotW = width - padL - padR;
      const plotH = height - padT - padB;
      const totalSpan = maxPos + maxNeg;
      const zeroY = padT + (maxPos / totalSpan) * plotH;
      const slotW = plotW / Math.max(buckets.length, 1);
      const barW = Math.max(4, Math.min(24, slotW * 0.68));

      let barsSvg = "";
      let xLabelsSvg = "";
      buckets.forEach((b, idx) => {
        const cx = padL + idx * slotW + slotW / 2;
        const x = cx - barW / 2;
        let yPos = zeroY;
        let yNeg = zeroY;
        const tipLines = [b.label];
        for (const s of series) {
          if (this._hidden.has(s.key)) continue;
          const v = b.values[s.key] || 0;
          if (v <= 0) continue;
          const h = (v / totalSpan) * plotH;
          tipLines.push(`${s.label}: ${v.toFixed(2)} kWh`);
          if (s.sign > 0) {
            yPos -= h;
            barsSvg += `<rect x="${x.toFixed(1)}" y="${yPos.toFixed(1)}" width="${barW.toFixed(1)}" height="${Math.max(1, h).toFixed(1)}" rx="1.5" fill="${s.color}"><title>${escapeHtml(tipLines.join("\n"))}</title></rect>`;
          } else {
            barsSvg += `<rect x="${x.toFixed(1)}" y="${yNeg.toFixed(1)}" width="${barW.toFixed(1)}" height="${Math.max(1, h).toFixed(1)}" rx="1.5" fill="${s.color}"><title>${escapeHtml(tipLines.join("\n"))}</title></rect>`;
            yNeg += h;
          }
        }
        if (b.short) {
          xLabelsSvg += `<text x="${cx.toFixed(1)}" y="${height - 7}" text-anchor="middle" class="axis-lbl">${escapeHtml(b.short)}</text>`;
        }
      });

      const legendHtml = series
        .map(
          (s) => `
          <button type="button" class="leg-btn ${this._hidden.has(s.key) ? "off" : ""}" data-key="${s.key}">
            <span class="leg-dot" style="background:${s.color}"></span>
            <span>${escapeHtml(s.label)}</span>
          </button>`
        )
        .join("");

      let summaryHtml = "";
      if (this._config.show_summary !== false) {
        const pvSum = buckets.reduce((a, b) => a + (b.values.solar || 0), 0);
        const costIds = this._getCostEntities();
        const costSum = this._sumStatChange(costIds.cost);
        const creditSum = this._sumStatChange(costIds.credit);
        const currency = this._hass?.config?.currency || "$";
        const pills = [`<span class="pill">PV ${pvSum.toFixed(1)} kWh</span>`];
        let net = null;
        if (
          this._range === "day" &&
          !this._config.cost_entity &&
          !this._config.credit_entity
        ) {
          const dailyNetEntity = findOptionalEntity(
            this._hass,
            DEFAULT_ENTITIES.dailyNetCost,
            "_daily_net_cost"
          );
          if (dailyNetEntity) {
            net = getNumericState(this._hass, dailyNetEntity);
            this._lastLiveNetSig = this._hass?.states?.[dailyNetEntity]?.state ?? "";
          }
        }
        if (net === null && (costSum !== null || creditSum !== null)) {
          net = (costSum || 0) - (creditSum || 0);
        }
        if (net !== null) {
          pills.push(`<span class="pill ${net < 0 ? "credit" : ""}">Net ${escapeHtml(formatCurrency(net, currency))}</span>`);
        }
        summaryHtml = `<div class="pills">${pills.join("")}</div>`;
      }

      this.shadowRoot.innerHTML = `
        <style>
          :host { display: block; }
          ha-card { padding: 16px; box-sizing: border-box; display: flex; flex-direction: column; gap: 10px; }
          .top { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px; }
          .title { font-size: 1.05rem; font-weight: 500; color: var(--primary-text-color); }
          .controls { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
          .switcher { display: inline-flex; border: 1px solid var(--divider-color, rgba(128,128,128,0.3)); border-radius: 8px; overflow: hidden; }
          .sw-btn { background: transparent; border: none; padding: 4px 10px; font-size: 0.78rem; color: var(--secondary-text-color); cursor: pointer; }
          .sw-btn.active { background: var(--primary-color, #5B84F6); color: #fff; font-weight: 600; }
          .pills { display: inline-flex; gap: 6px; }
          .pill { font-size: 0.75rem; font-weight: 600; padding: 3px 8px; border-radius: 999px; background: var(--secondary-background-color, rgba(128,128,128,0.14)); color: var(--primary-text-color); font-variant-numeric: tabular-nums; }
          .pill.credit { color: ${COLORS.battery}; }
          .legend { display: flex; flex-wrap: wrap; gap: 6px 12px; }
          .leg-btn { display: inline-flex; align-items: center; gap: 5px; background: none; border: none; padding: 0; font-size: 0.78rem; color: var(--primary-text-color); cursor: pointer; }
          .leg-btn.off { opacity: 0.4; text-decoration: line-through; }
          .leg-dot { width: 8px; height: 8px; border-radius: 2px; }
          svg.bars { width: 100%; height: auto; display: block; }
          .axis-lbl { font-size: 10px; fill: var(--secondary-text-color); }
          .zero-line { stroke: var(--divider-color, rgba(128,128,128,0.45)); stroke-width: 1; }
        </style>
        <ha-card>
          <div class="top">
            <div class="title">${escapeHtml(title)}</div>
            <div class="controls">
              ${summaryHtml}
              <div class="switcher">
                ${["day", "week", "month", "year"]
                  .map(
                    (r) =>
                      `<button type="button" class="sw-btn ${this._range === r ? "active" : ""}" data-range="${r}">${r[0].toUpperCase() + r.slice(1)}</button>`
                  )
                  .join("")}
              </div>
            </div>
          </div>
          <div class="legend">${legendHtml}</div>
          <svg class="bars" viewBox="0 0 ${width} ${height}" role="img" aria-label="${escapeHtml(title)}">
            <text x="${padL - 6}" y="${padT + 8}" text-anchor="end" class="axis-lbl">+${maxPos.toFixed(0)}</text>
            <text x="${padL - 6}" y="${zeroY.toFixed(1)}" text-anchor="end" dominant-baseline="central" class="axis-lbl">0</text>
            <text x="${padL - 6}" y="${height - padB}" text-anchor="end" class="axis-lbl">-${maxNeg.toFixed(0)}</text>
            <line x1="${padL}" y1="${zeroY.toFixed(1)}" x2="${width - padR}" y2="${zeroY.toFixed(1)}" class="zero-line" />
            ${barsSvg}
            ${xLabelsSvg}
          </svg>
        </ha-card>
      `;

      this.shadowRoot.querySelectorAll(".sw-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          this._range = btn.getAttribute("data-range");
          this._fetchStats(true);
        });
      });
      this.shadowRoot.querySelectorAll(".leg-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          const key = btn.getAttribute("data-key");
          if (this._hidden.has(key)) this._hidden.delete(key);
          else this._hidden.add(key);
          this._render();
        });
      });
    }
  }

  /* ------------------------------------------------------------------ *
   * Card 7: Electricity Cost Summary
   * ------------------------------------------------------------------ */

  class SungrowCostCard extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this._config = {};
      this._hass = null;
      this._lastSig = null;
    }

    static getStubConfig(hass) {
      return {
        title: "Electricity Cost",
        price_entity: findOptionalEntity(
          hass,
          DEFAULT_ENTITIES.currentPrice,
          "_current_electricity_price"
        ),
        fit_entity: findOptionalEntity(
          hass,
          DEFAULT_ENTITIES.currentFit,
          "_current_feed_in_tariff"
        ),
        today_net_entity: findOptionalEntity(
          hass,
          DEFAULT_ENTITIES.dailyNetCost,
          "_daily_net_cost"
        ),
        yesterday_net_entity: findOptionalEntity(
          hass,
          DEFAULT_ENTITIES.yesterdayNetCost,
          "_yesterday_net_cost"
        ),
      };
    }

    static getConfigForm() {
      return {
        schema: [
          { name: "title", selector: { text: {} } },
          { name: "price_entity", selector: { entity: { domain: "sensor" } } },
          { name: "fit_entity", selector: { entity: { domain: "sensor" } } },
          { name: "today_net_entity", selector: { entity: { domain: "sensor" } } },
          { name: "yesterday_net_entity", selector: { entity: { domain: "sensor" } } },
        ],
        computeLabel: (schema) => {
          const labels = {
            title: "Card title",
            price_entity: "Current electricity price",
            fit_entity: "Current feed-in tariff",
            today_net_entity: "Daily net cost (today)",
            yesterday_net_entity: "Yesterday net cost",
          };
          return labels[schema.name] || schema.name;
        },
      };
    }

    setConfig(config) {
      this._config = { ...config };
      this._lastSig = null;
      this._render();
    }

    _resolve() {
      const cfg = this._config;
      return {
        price:
          cfg.price_entity ||
          findOptionalEntity(
            this._hass,
            DEFAULT_ENTITIES.currentPrice,
            "_current_electricity_price"
          ),
        fit:
          cfg.fit_entity ||
          findOptionalEntity(
            this._hass,
            DEFAULT_ENTITIES.currentFit,
            "_current_feed_in_tariff"
          ),
        today:
          cfg.today_net_entity ||
          findOptionalEntity(
            this._hass,
            DEFAULT_ENTITIES.dailyNetCost,
            "_daily_net_cost"
          ),
        yesterday:
          cfg.yesterday_net_entity ||
          findOptionalEntity(
            this._hass,
            DEFAULT_ENTITIES.yesterdayNetCost,
            "_yesterday_net_cost"
          ),
      };
    }

    set hass(hass) {
      this._hass = hass;
      const e = this._resolve();
      const pricePeriod =
        (e.price && hass?.states?.[e.price]?.attributes?.tariff_period) || "";
      const fitPeriod =
        (e.fit && hass?.states?.[e.fit]?.attributes?.tariff_period) || "";
      const sig =
        Object.values(e)
          .map((id) => `${id}:${id && hass?.states?.[id] ? hass.states[id].state : ""}`)
          .join("|") + `|${pricePeriod}|${fitPeriod}`;
      if (sig !== this._lastSig) {
        this._lastSig = sig;
        this._render();
      }
    }

    getCardSize() {
      return 3;
    }

    getGridOptions() {
      return { rows: 3, columns: 6, min_rows: 3, min_columns: 4 };
    }

    _render() {
      if (!this.shadowRoot) return;
      const title = this._config.title || "Electricity Cost";
      const e = this._resolve();
      const currency = this._hass?.config?.currency || "$";

      const priceVal = getNumericState(this._hass, e.price);
      const fitVal = getNumericState(this._hass, e.fit);
      const todayVal = getNumericState(this._hass, e.today);
      const yestVal = getNumericState(this._hass, e.yesterday);

      const pricePeriod =
        (e.price && this._hass?.states?.[e.price]?.attributes?.tariff_period) || "";
      const fitPeriod =
        (e.fit && this._hass?.states?.[e.fit]?.attributes?.tariff_period) || "";

      const hasAny = Boolean(e.price || e.fit || e.today || e.yesterday);
      const bodyHtml = !hasAny
        ? `<div class="empty">Enable <strong>Electricity pricing &amp; cost tracker</strong> in Sungrow EMS Configure options to populate this card.</div>`
        : `
          <div class="grid">
            <div class="tile" data-entity="${escapeHtml(e.price)}">
              <div class="bar" style="background:${COLORS.grid}"></div>
              <div>
                <div class="lbl">Current price${pricePeriod ? ` · ${escapeHtml(String(pricePeriod).replace(/_/g, " "))}` : ""}</div>
                <div class="val">${priceVal !== null ? `${escapeHtml(formatCurrency(priceVal, currency, 3))}<span class="u">/kWh</span>` : "--"}</div>
              </div>
            </div>
            <div class="tile" data-entity="${escapeHtml(e.fit)}">
              <div class="bar" style="background:${COLORS.gridExport}"></div>
              <div>
                <div class="lbl">Feed-in tariff${fitPeriod ? ` · ${escapeHtml(String(fitPeriod).replace(/_/g, " "))}` : ""}</div>
                <div class="val">${fitVal !== null ? `${escapeHtml(formatCurrency(fitVal, currency, 3))}<span class="u">/kWh</span>` : "--"}</div>
              </div>
            </div>
            <div class="tile" data-entity="${escapeHtml(e.today)}">
              <div class="bar" style="background:${todayVal !== null && todayVal < 0 ? COLORS.battery : COLORS.solar}"></div>
              <div>
                <div class="lbl">Net cost today</div>
                <div class="val ${todayVal !== null && todayVal < 0 ? "credit" : ""}">${escapeHtml(formatCurrency(todayVal, currency, 2))}</div>
              </div>
            </div>
            <div class="tile" data-entity="${escapeHtml(e.yesterday)}">
              <div class="bar" style="background:${yestVal !== null && yestVal < 0 ? COLORS.battery : COLORS.grid}"></div>
              <div>
                <div class="lbl">Yesterday net</div>
                <div class="val ${yestVal !== null && yestVal < 0 ? "credit" : ""}">${escapeHtml(formatCurrency(yestVal, currency, 2))}</div>
              </div>
            </div>
          </div>
        `;

      this.shadowRoot.innerHTML = `
        <style>
          :host { display: block; }
          ha-card { padding: 16px; box-sizing: border-box; display: flex; flex-direction: column; gap: 12px; }
          .title { font-size: 1.05rem; font-weight: 500; color: var(--primary-text-color); }
          .grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
          .tile { display: flex; align-items: stretch; gap: 10px; padding: 8px; border-radius: 10px; cursor: pointer; background: var(--secondary-background-color, rgba(128,128,128,0.08)); }
          .tile:hover { filter: brightness(1.06); }
          .bar { width: 4px; border-radius: 4px; flex: 0 0 4px; }
          .lbl { font-size: 0.76rem; color: var(--secondary-text-color); text-transform: capitalize; }
          .val { font-size: 1.15rem; font-weight: 600; color: var(--primary-text-color); font-variant-numeric: tabular-nums; margin-top: 2px; }
          .val.credit { color: ${COLORS.battery}; }
          .u { font-size: 0.74rem; font-weight: 400; color: var(--secondary-text-color); margin-left: 2px; }
          .empty { font-size: 0.85rem; color: var(--secondary-text-color); line-height: 1.4; }
        </style>
        <ha-card>
          <div class="title">${escapeHtml(title)}</div>
          ${bodyHtml}
        </ha-card>
      `;

      this.shadowRoot.querySelectorAll(".tile[data-entity]").forEach((el) => {
        el.addEventListener("click", () => openMoreInfo(this, el.getAttribute("data-entity")));
      });
    }
  }

  /* ------------------------------------------------------------------ *
   * Card 8: Overnight Planner (Compact Load, Reserve & Surplus Summary)
   * ------------------------------------------------------------------ */

  class SungrowPlannerCard extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this._config = {};
      this._hass = null;
      this._lastSig = "";
    }

    static getStubConfig(hass) {
      const cfg = {
        title: "Overnight Planner",
        predicted_load_entity: findOptionalEntity(
          hass,
          DEFAULT_ENTITIES.predictedOvernightLoad,
          "_predicted_overnight_load"
        ),
        required_soc_entity: findOptionalEntity(
          hass,
          DEFAULT_ENTITIES.requiredOvernightSoc,
          "_required_overnight_soc"
        ),
        surplus_kwh_entity: findOptionalEntity(
          hass,
          DEFAULT_ENTITIES.exportableSurplusKwh,
          "_exportable_battery_surplus"
        ),
        surplus_soc_entity: findOptionalEntity(
          hass,
          DEFAULT_ENTITIES.exportableSurplusSoc,
          "_exportable_surplus_soc"
        ),
        sunrise_soc_entity: findOptionalEntity(
          hass,
          DEFAULT_ENTITIES.estimatedSunriseSoc,
          "_estimated_sunrise_soc"
        ),
        battery_soc_entity: findOptionalEntity(
          hass,
          DEFAULT_ENTITIES.batterySoc,
          "_battery_soc"
        ),
      };
      const fitEntity = findOptionalEntity(
        hass,
        DEFAULT_ENTITIES.currentFit,
        "_current_feed_in_tariff"
      );
      if (fitEntity) cfg.export_rate_entity = fitEntity;
      const netEntity = findOptionalEntity(
        hass,
        DEFAULT_ENTITIES.dailyNetCost,
        "_daily_net_cost"
      );
      if (netEntity) cfg.daily_net_cost_entity = netEntity;
      return cfg;
    }

    static getConfigForm() {
      return {
        schema: [
          { name: "title", selector: { text: {} } },
          { name: "predicted_load_entity", selector: { entity: { domain: "sensor" } } },
          { name: "required_soc_entity", selector: { entity: { domain: "sensor" } } },
          { name: "surplus_kwh_entity", selector: { entity: { domain: "sensor" } } },
          { name: "surplus_soc_entity", selector: { entity: { domain: "sensor" } } },
          { name: "sunrise_soc_entity", selector: { entity: { domain: "sensor" } } },
          { name: "battery_soc_entity", selector: { entity: { domain: "sensor" } } },
          {
            name: "export_rate_entity",
            selector: { entity: { domain: ["sensor", "input_number", "number"] } },
          },
          {
            name: "export_rate",
            selector: { number: { min: 0, max: 10, step: 0.001, mode: "box" } },
          },
          { name: "daily_net_cost_entity", selector: { entity: { domain: "sensor" } } },
        ],
        computeLabel: (schema) => {
          const labels = {
            title: "Card title",
            predicted_load_entity: "Predicted overnight load",
            required_soc_entity: "Required overnight SoC",
            surplus_kwh_entity: "Exportable battery surplus (kWh)",
            surplus_soc_entity: "Exportable surplus SoC (%)",
            sunrise_soc_entity: "Estimated sunrise SoC",
            battery_soc_entity: "Battery SoC (%)",
            export_rate_entity:
              "Export / feed-in tariff entity (optional, uses peak FiT if available)",
            export_rate: "Fixed export rate override (optional, per kWh)",
            daily_net_cost_entity:
              "Daily net cost entity (optional, for projected daily charge)",
          };
          return labels[schema.name] || schema.name;
        },
      };
    }

    setConfig(config) {
      this._config = { ...(config || {}) };
      this._lastSig = "";
      this._render();
    }

    _resolve() {
      const cfg = this._config;
      const hasExplicitConfig = Object.keys(cfg).some(
        (k) =>
          k !== "type" &&
          k !== "title" &&
          k !== "grid_options" &&
          k !== "visibility"
      );
      const hasManualRate =
        cfg.export_rate !== undefined &&
        cfg.export_rate !== null &&
        cfg.export_rate !== "" &&
        Number.isFinite(Number(cfg.export_rate)) &&
        Number(cfg.export_rate) >= 0;
      const manualRate = hasManualRate ? Number(cfg.export_rate) : null;
      return {
        load:
          cfg.predicted_load_entity ||
          findOptionalEntity(
            this._hass,
            DEFAULT_ENTITIES.predictedOvernightLoad,
            "_predicted_overnight_load"
          ),
        reqSoc:
          cfg.required_soc_entity ||
          findOptionalEntity(
            this._hass,
            DEFAULT_ENTITIES.requiredOvernightSoc,
            "_required_overnight_soc"
          ),
        surplusKwh:
          cfg.surplus_kwh_entity ||
          findOptionalEntity(
            this._hass,
            DEFAULT_ENTITIES.exportableSurplusKwh,
            "_exportable_battery_surplus"
          ),
        surplusSoc:
          cfg.surplus_soc_entity ||
          findOptionalEntity(
            this._hass,
            DEFAULT_ENTITIES.exportableSurplusSoc,
            "_exportable_surplus_soc"
          ),
        sunriseSoc:
          cfg.sunrise_soc_entity ||
          findOptionalEntity(
            this._hass,
            DEFAULT_ENTITIES.estimatedSunriseSoc,
            "_estimated_sunrise_soc"
          ),
        soc:
          cfg.battery_soc_entity ||
          findOptionalEntity(
            this._hass,
            DEFAULT_ENTITIES.batterySoc,
            "_battery_soc"
          ),
        exportRateEntity: hasExplicitConfig
          ? cfg.export_rate_entity || ""
          : findOptionalEntity(
              this._hass,
              DEFAULT_ENTITIES.currentFit,
              "_current_feed_in_tariff"
            ),
        manualRate,
        dailyNet: hasExplicitConfig
          ? cfg.daily_net_cost_entity || ""
          : findOptionalEntity(
              this._hass,
              DEFAULT_ENTITIES.dailyNetCost,
              "_daily_net_cost"
            ),
      };
    }

    _hasBottomRow() {
      const e = this._resolve();
      return Boolean(e.exportRateEntity || e.manualRate !== null || e.dailyNet);
    }

    set hass(hass) {
      this._hass = hass;
      const e = this._resolve();
      const loadAttrs = e.load && hass?.states?.[e.load]?.attributes;
      const fitAttrs =
        e.exportRateEntity && hass?.states?.[e.exportRateEntity]?.attributes;
      const entityIds = [
        e.load,
        e.reqSoc,
        e.surplusKwh,
        e.surplusSoc,
        e.sunriseSoc,
        e.soc,
        e.exportRateEntity,
        e.dailyNet,
      ];
      const sig =
        entityIds
          .map((id) => `${id}:${id && hass?.states?.[id] ? hass.states[id].state : ""}`)
          .join("|") +
        `|${loadAttrs?.next_refill_time || ""}|${loadAttrs?.refill_source || ""}` +
        `|${loadAttrs?.low_solar_active ?? ""}|${loadAttrs?.hours_to_refill ?? ""}` +
        `|${loadAttrs?.learned_days ?? ""}|${loadAttrs?.forecast_tomorrow_kwh ?? ""}` +
        `|${e.manualRate ?? ""}|${fitAttrs?.fit_peak_rate ?? ""}|${fitAttrs?.fit_peak_cap_kwh ?? ""}` +
        `|${fitAttrs?.fit_peak_used_kwh ?? ""}|${fitAttrs?.fit_default_rate ?? ""}`;
      if (sig !== this._lastSig) {
        this._lastSig = sig;
        this._render();
      }
    }

    getCardSize() {
      return this._hasBottomRow() ? 5 : 4;
    }

    getGridOptions() {
      const hasBottom = this._hasBottomRow();
      return {
        rows: hasBottom ? 5 : 4,
        columns: 6,
        min_rows: hasBottom ? 4 : 3,
        min_columns: 6,
      };
    }

    _computeExportCredit(surplusKwh, e, currency) {
      const surplus = surplusKwh !== null ? Math.max(0, surplusKwh) : null;

      if (e.manualRate !== null) {
        return {
          credit: surplus !== null ? surplus * e.manualRate : null,
          sub: `@ ${formatCurrency(e.manualRate, currency, 3)}/kWh`,
        };
      }

      if (!e.exportRateEntity || !this._hass?.states?.[e.exportRateEntity]) {
        return { credit: null, sub: "" };
      }

      const fitAttrs = this._hass.states[e.exportRateEntity].attributes || {};
      const liveRate = getNumericState(this._hass, e.exportRateEntity);
      const peakRate =
        typeof fitAttrs.fit_peak_rate === "number" && fitAttrs.fit_peak_rate > 0
          ? fitAttrs.fit_peak_rate
          : null;

      if (peakRate !== null) {
        const cap =
          typeof fitAttrs.fit_peak_cap_kwh === "number" && fitAttrs.fit_peak_cap_kwh > 0
            ? fitAttrs.fit_peak_cap_kwh
            : 0;
        const used =
          typeof fitAttrs.fit_peak_used_kwh === "number" && fitAttrs.fit_peak_used_kwh >= 0
            ? fitAttrs.fit_peak_used_kwh
            : 0;
        const defaultRate =
          typeof fitAttrs.fit_default_rate === "number"
            ? fitAttrs.fit_default_rate
            : liveRate ?? 0;

        if (surplus === null) {
          return {
            credit: null,
            sub: `@ ${formatCurrency(peakRate, currency, 3)}/kWh peak`,
          };
        }

        if (cap > 0) {
          const peakRem = Math.max(0, cap - used);
          const peakKwh = Math.min(surplus, peakRem);
          const restKwh = Math.max(0, surplus - peakKwh);
          const credit = peakKwh * peakRate + restKwh * defaultRate;
          const sub =
            restKwh > 0
              ? `@ ${formatCurrency(peakRate, currency, 3)} peak (${peakKwh.toFixed(1)} kWh cap)`
              : `@ ${formatCurrency(peakRate, currency, 3)}/kWh peak`;
          return { credit, sub };
        }

        return {
          credit: surplus * peakRate,
          sub: `@ ${formatCurrency(peakRate, currency, 3)}/kWh peak`,
        };
      }

      if (liveRate !== null) {
        return {
          credit: surplus !== null ? surplus * liveRate : null,
          sub: `@ ${formatCurrency(liveRate, currency, 3)}/kWh`,
        };
      }

      return { credit: null, sub: "" };
    }

    _render() {
      if (!this.shadowRoot) return;
      const title = this._config.title || "Overnight Planner";
      const e = this._resolve();
      const currency = this._hass?.config?.currency || "$";

      const loadVal = getNumericState(this._hass, e.load);
      const reqSoc = getNumericState(this._hass, e.reqSoc);
      const surplusKwh = getNumericState(this._hass, e.surplusKwh);
      const surplusSoc = getNumericState(this._hass, e.surplusSoc);
      const sunriseSoc = getNumericState(this._hass, e.sunriseSoc);
      const curSoc = getNumericState(this._hass, e.soc);

      const showCreditTile = Boolean(e.exportRateEntity || e.manualRate !== null);
      const showProjectedTile = Boolean(e.dailyNet);
      const { credit: expectedCredit, sub: creditSub } = showCreditTile
        ? this._computeExportCredit(surplusKwh, e, currency)
        : { credit: null, sub: "" };
      const currentNet = showProjectedTile ? getNumericState(this._hass, e.dailyNet) : null;
      const projectedNet =
        currentNet !== null && expectedCredit !== null
          ? currentNet - expectedCredit
          : null;
      const projectedSub =
        currentNet !== null
          ? `now ${formatCurrency(currentNet, currency, 2)}`
          : "";

      const attrs = (e.load && this._hass?.states?.[e.load]?.attributes) || {};
      const refillSource = attrs.refill_source || "";
      const lowSolar = Boolean(attrs.low_solar_active);
      const hoursLeft =
        typeof attrs.hours_to_refill === "number" ? attrs.hours_to_refill : null;
      const learnedDays =
        typeof attrs.learned_days === "number" ? attrs.learned_days : null;
      const forecastTmr =
        typeof attrs.forecast_tomorrow_kwh === "number"
          ? attrs.forecast_tomorrow_kwh
          : null;

      let refillTimeLabel = "";
      if (attrs.next_refill_time) {
        const dt = new Date(attrs.next_refill_time);
        if (!Number.isNaN(dt.getTime())) {
          refillTimeLabel = `${String(dt.getHours()).padStart(2, "0")}:${String(
            dt.getMinutes()
          ).padStart(2, "0")}`;
        }
      }
      const sourceLabel =
        refillSource === "free_energy_window" || refillSource === "pricing_special_window"
          ? "Free window"
          : "Solar";
      const badgeText = refillTimeLabel
        ? `${sourceLabel} ${refillTimeLabel}`
        : "";

      const hasAny = Boolean(
        e.load || e.reqSoc || e.surplusKwh || e.surplusSoc || e.sunriseSoc
      );

      let progressHtml = "";
      if (hasAny && curSoc !== null && reqSoc !== null) {
        const clampedCur = Math.max(0, Math.min(100, curSoc));
        const clampedReq = Math.max(0, Math.min(100, reqSoc));
        const hasSurplus = clampedCur > clampedReq;
        progressHtml = `
          <div class="soc-bar-wrap" title="Battery SoC ${clampedCur.toFixed(0)}% vs Required ${clampedReq.toFixed(0)}%">
            <div class="soc-bar-bg">
              <div class="soc-bar-fill" style="width:${clampedCur.toFixed(1)}%;background:${hasSurplus ? COLORS.battery : COLORS.solar};"></div>
              <div class="soc-bar-marker" style="left:${clampedReq.toFixed(1)}%;"></div>
            </div>
            <div class="soc-bar-meta">
              <span>SoC ${clampedCur.toFixed(0)}%</span>
              <span>Req ${clampedReq.toFixed(0)}%</span>
            </div>
          </div>
        `;
      }

      const loadSub =
        hoursLeft !== null
          ? `next ${hoursLeft.toFixed(1)} h`
          : learnedDays !== null
            ? `${learnedDays.toFixed(1)} d learned`
            : "";
      const surplusSub =
        surplusSoc !== null ? `${surplusSoc.toFixed(1)} % SoC` : "";
      const sunriseSub =
        forecastTmr !== null
          ? `tmr ${forecastTmr.toFixed(1)} kWh`
          : learnedDays !== null
            ? `${learnedDays.toFixed(1)} d learned`
            : "";

      const creditTileHtml = showCreditTile
        ? `
            <div class="tile" data-entity="${escapeHtml(e.exportRateEntity)}">
              <div class="bar" style="background:${COLORS.gridExport}"></div>
              <div class="tile-body">
                <div class="lbl">Expected export credit</div>
                <div class="val ${expectedCredit !== null && expectedCredit > 0 ? "surplus" : ""}">${expectedCredit !== null ? escapeHtml(formatCurrency(expectedCredit, currency, 2)) : "--"}</div>
                ${creditSub ? `<div class="sub">${escapeHtml(creditSub)}</div>` : ""}
              </div>
            </div>
          `
        : "";

      const projectedTileHtml = showProjectedTile
        ? `
            <div class="tile" data-entity="${escapeHtml(e.dailyNet)}">
              <div class="bar" style="background:${projectedNet !== null && projectedNet < 0 ? COLORS.battery : COLORS.solar}"></div>
              <div class="tile-body">
                <div class="lbl">Projected daily charge</div>
                <div class="val ${projectedNet !== null && projectedNet < 0 ? "surplus" : ""}">${projectedNet !== null ? escapeHtml(formatCurrency(projectedNet, currency, 2)) : "--"}</div>
                ${projectedSub ? `<div class="sub">${escapeHtml(projectedSub)}</div>` : ""}
              </div>
            </div>
          `
        : "";

      const bodyHtml = !hasAny
        ? `<div class="empty">Enable <strong>Battery &amp; overnight load planner</strong> in Sungrow EMS Configure options to populate this card.</div>`
        : `
          ${progressHtml}
          <div class="grid">
            <div class="tile" data-entity="${escapeHtml(e.load)}">
              <div class="bar" style="background:${COLORS.home}"></div>
              <div class="tile-body">
                <div class="lbl">Predicted load</div>
                <div class="val">${loadVal !== null ? `${loadVal.toFixed(2)}<span class="u">kWh</span>` : "--"}</div>
                ${loadSub ? `<div class="sub">${escapeHtml(loadSub)}</div>` : ""}
              </div>
            </div>
            <div class="tile" data-entity="${escapeHtml(e.reqSoc)}">
              <div class="bar" style="background:${COLORS.solar}"></div>
              <div class="tile-body">
                <div class="lbl">Required SoC</div>
                <div class="val">${reqSoc !== null ? `${reqSoc.toFixed(1)}<span class="u">%</span>` : "--"}</div>
                <div class="sub">incl. safety buffer</div>
              </div>
            </div>
            <div class="tile" data-entity="${escapeHtml(e.surplusKwh)}">
              <div class="bar" style="background:${surplusKwh !== null && surplusKwh > 0 ? COLORS.battery : COLORS.grid}"></div>
              <div class="tile-body">
                <div class="lbl">Exportable surplus</div>
                <div class="val ${surplusKwh !== null && surplusKwh > 0 ? "surplus" : ""}">${surplusKwh !== null ? `${surplusKwh.toFixed(2)}<span class="u">kWh</span>` : "--"}</div>
                ${surplusSub ? `<div class="sub">${escapeHtml(surplusSub)}</div>` : ""}
              </div>
            </div>
            <div class="tile" data-entity="${escapeHtml(e.sunriseSoc)}">
              <div class="bar" style="background:${COLORS.soc}"></div>
              <div class="tile-body">
                <div class="lbl">Est. sunrise SoC</div>
                <div class="val">${sunriseSoc !== null ? `${sunriseSoc.toFixed(1)}<span class="u">%</span>` : "--"}</div>
                ${sunriseSub ? `<div class="sub">${escapeHtml(sunriseSub)}</div>` : ""}
              </div>
            </div>
            ${creditTileHtml}
            ${projectedTileHtml}
          </div>
        `;

      this.shadowRoot.innerHTML = `
        <style>
          :host { display: block; }
          ha-card { padding: 16px; box-sizing: border-box; display: flex; flex-direction: column; gap: 10px; }
          .hdr { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: nowrap; }
          .title { font-size: 1.05rem; font-weight: 500; color: var(--primary-text-color); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; min-width: 0; }
          .badge { font-size: 0.72rem; font-weight: 500; padding: 2px 8px; border-radius: 999px; background: rgba(245,147,34,0.16); color: ${COLORS.solar}; white-space: nowrap; flex: 0 0 auto; }
          .badge.low { background: rgba(91,132,246,0.18); color: ${COLORS.grid}; }
          .soc-bar-wrap { display: flex; flex-direction: column; gap: 4px; }
          .soc-bar-bg { position: relative; height: 8px; border-radius: 6px; background: var(--secondary-background-color, rgba(128,128,128,0.18)); overflow: visible; }
          .soc-bar-fill { height: 100%; border-radius: 6px; transition: width 0.3s ease; }
          .soc-bar-marker { position: absolute; top: -2px; bottom: -2px; width: 2px; background: var(--primary-text-color); border-radius: 2px; }
          .soc-bar-meta { display: flex; justify-content: space-between; font-size: 0.72rem; color: var(--secondary-text-color); font-variant-numeric: tabular-nums; }
          .grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
          .tile { display: flex; align-items: stretch; gap: 8px; padding: 8px 10px; border-radius: 10px; cursor: pointer; background: var(--secondary-background-color, rgba(128,128,128,0.08)); min-width: 0; overflow: hidden; }
          .tile:hover { filter: brightness(1.06); }
          .bar { width: 4px; border-radius: 4px; flex: 0 0 4px; }
          .tile-body { min-width: 0; flex: 1 1 auto; }
          .lbl { font-size: 0.74rem; color: var(--secondary-text-color); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
          .val { font-size: 1.08rem; font-weight: 600; color: var(--primary-text-color); font-variant-numeric: tabular-nums; margin-top: 2px; white-space: nowrap; }
          .val.surplus { color: ${COLORS.battery}; }
          .sub { font-size: 0.7rem; color: var(--secondary-text-color); margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
          .u { font-size: 0.74rem; font-weight: 400; color: var(--secondary-text-color); margin-left: 2px; }
          .empty { font-size: 0.85rem; color: var(--secondary-text-color); line-height: 1.4; }
        </style>
        <ha-card>
          <div class="hdr">
            <div class="title">${escapeHtml(title)}</div>
            ${badgeText ? `<span class="badge ${lowSolar ? "low" : ""}">${escapeHtml(badgeText)}</span>` : ""}
          </div>
          ${bodyHtml}
        </ha-card>
      `;

      this.shadowRoot.querySelectorAll(".tile[data-entity]").forEach((el) => {
        el.addEventListener("click", () => openMoreInfo(this, el.getAttribute("data-entity")));
      });
    }
  }

  /* ------------------------------------------------------------------ *
   * Card 9: Energy Distribution (Day / Week / Month / Year / Lifetime)
   * ------------------------------------------------------------------ */

  class SungrowEnergyDistributionCard extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this._config = {};
      this._hass = null;
      this._range = "day";
      this._stats = null;
      this._fetching = false;
      this._lastFetch = 0;
    }

    static getStubConfig(hass) {
      return {
        title: "Energy Distribution",
        default_range: "day",
        pv_entity: findEntity(hass, DEFAULT_ENTITIES.totalPv, "_total_pv_generation"),
        import_entity: findEntity(
          hass,
          [DEFAULT_ENTITIES.totalImport, DEFAULT_ENTITIES.totalImportFallback],
          "_grid_import_safe"
        ),
        export_entity: findEntity(
          hass,
          [DEFAULT_ENTITIES.totalExport, DEFAULT_ENTITIES.totalExportFallback],
          "_grid_export_safe"
        ),
        charge_entity: findOptionalEntity(
          hass,
          DEFAULT_ENTITIES.totalCharge,
          "_total_battery_charge_cumulative"
        ),
        discharge_entity: findOptionalEntity(
          hass,
          DEFAULT_ENTITIES.totalDischarge,
          "_total_battery_discharge"
        ),
        ev_entity: findOptionalEntity(
          hass,
          [DEFAULT_ENTITIES.ac22TotalEnergy, DEFAULT_ENTITIES.totalEvCharge],
          "_total_ev_charge_energy"
        ),
      };
    }

    static getConfigForm() {
      return {
        schema: [
          { name: "title", selector: { text: {} } },
          {
            name: "default_range",
            selector: {
              select: {
                mode: "dropdown",
                options: [
                  { value: "day", label: "Day" },
                  { value: "week", label: "Week (7 days)" },
                  { value: "month", label: "Month" },
                  { value: "year", label: "Year" },
                ],
              },
            },
          },
          { name: "pv_entity", selector: { entity: { domain: "sensor" } } },
          { name: "import_entity", selector: { entity: { domain: "sensor" } } },
          { name: "export_entity", selector: { entity: { domain: "sensor" } } },
          { name: "charge_entity", selector: { entity: { domain: "sensor" } } },
          { name: "discharge_entity", selector: { entity: { domain: "sensor" } } },
          { name: "ev_entity", selector: { entity: { domain: "sensor" } } },
        ],
        computeLabel: (schema) => {
          const labels = {
            title: "Card title",
            default_range: "Default period",
            pv_entity: "Total PV generation (kWh)",
            import_entity: "Grid import total (kWh)",
            export_entity: "Grid export total (kWh)",
            charge_entity: "Total battery charge (kWh, optional)",
            discharge_entity: "Total battery discharge (kWh, optional)",
            ev_entity: "EV charge energy total (kWh, optional)",
          };
          return labels[schema.name] || schema.name;
        },
      };
    }

    setConfig(config) {
      const allowed = new Set(["day", "week", "month", "year"]);
      this._config = { default_range: "day", ...(config || {}) };
      this._range = allowed.has(this._config.default_range)
        ? this._config.default_range
        : "day";
      this._stats = null;
      this._lastFetch = 0;
      this._render();
      if (this._hass) this._fetchStats(true);
    }

    set hass(hass) {
      const first = !this._hass;
      this._hass = hass;
      if (first || Date.now() - this._lastFetch > 60_000) {
        this._fetchStats(first);
      }
    }

    getCardSize() {
      return 7;
    }

    getGridOptions() {
      return { rows: 7, columns: 9, min_rows: 6, min_columns: 7 };
    }

    _resolveEntities() {
      const cfg = this._config;
      return {
        pv:
          cfg.pv_entity ||
          findEntity(this._hass, DEFAULT_ENTITIES.totalPv, "_total_pv_generation"),
        import:
          cfg.import_entity ||
          findEntity(
            this._hass,
            [DEFAULT_ENTITIES.totalImport, DEFAULT_ENTITIES.totalImportFallback],
            "_grid_import_safe"
          ),
        export:
          cfg.export_entity ||
          findEntity(
            this._hass,
            [DEFAULT_ENTITIES.totalExport, DEFAULT_ENTITIES.totalExportFallback],
            "_grid_export_safe"
          ),
        charge:
          cfg.charge_entity ||
          findOptionalEntity(
            this._hass,
            DEFAULT_ENTITIES.totalCharge,
            "_total_battery_charge_cumulative"
          ),
        discharge:
          cfg.discharge_entity ||
          findOptionalEntity(
            this._hass,
            DEFAULT_ENTITIES.totalDischarge,
            "_total_battery_discharge"
          ),
        ev:
          cfg.ev_entity ||
          findOptionalEntity(
            this._hass,
            [DEFAULT_ENTITIES.ac22TotalEnergy, DEFAULT_ENTITIES.totalEvCharge],
            "_total_ev_charge_energy"
          ),
      };
    }

    async _fetchStats(force) {
      if (!this._hass) return;
      if (!force && (this._fetching || Date.now() - this._lastFetch < 55_000)) return;

      const e = this._resolveEntities();
      const statisticIds = Object.values(e).filter(Boolean);
      if (statisticIds.length === 0) {
        this._stats = {};
        this._render();
        return;
      }

      const seq = (this._fetchSeq = (this._fetchSeq || 0) + 1);
      this._fetching = true;
      try {
        const now = new Date();
        let start;
        let period = "hour";
        if (this._range === "day") {
          start = new Date(now.getFullYear(), now.getMonth(), now.getDate(), 0, 0, 0, 0);
          period = "hour";
        } else if (this._range === "week") {
          start = new Date(now.getFullYear(), now.getMonth(), now.getDate() - 6, 0, 0, 0, 0);
          period = "day";
        } else if (this._range === "month") {
          start = new Date(now.getFullYear(), now.getMonth(), 1, 0, 0, 0, 0);
          period = "day";
        } else {
          start = new Date(now.getFullYear(), 0, 1, 0, 0, 0, 0);
          period = "month";
        }

        const res = await this._hass.callWS({
          type: "recorder/statistics_during_period",
          start_time: start.toISOString(),
          end_time: now.toISOString(),
          statistic_ids: statisticIds,
          period,
          types: ["change"],
        });
        if (seq !== this._fetchSeq) return;
        this._stats = res || {};
        this._lastFetch = Date.now();
      } catch (_err) {
        if (seq === this._fetchSeq) {
          this._stats = this._stats || {};
        }
      } finally {
        if (seq === this._fetchSeq) {
          this._fetching = false;
          this._render();
        }
      }
    }

    _periodEnergyKwh(entityId) {
      if (!entityId) return null;
      const rows = this._stats?.[entityId];
      if (!rows) {
        return this._stats ? 0 : null;
      }
      let sum = 0;
      for (const r of rows) {
        const ch = Number(r.change);
        if (Number.isFinite(ch) && ch > 0) sum += ch;
      }
      const unit = String(getUnit(this._hass, entityId, "kWh")).trim().toLowerCase();
      if (unit === "wh") return sum / 1000;
      if (unit === "mwh") return sum * 1000;
      return sum;
    }

    _flowPath(id, d, kwh, color, reverse = false) {
      const active = kwh > 0.05;
      const baseLine = `<path id="${id}" d="${d}" fill="none" stroke="${active ? color : "var(--divider-color, rgba(128,128,128,0.35))"}" stroke-width="${active ? 2.4 : 1.5}" stroke-linecap="round" opacity="${active ? 0.88 : 0.45}" />`;
      if (!active) return baseLine;
      const keyPoints = reverse ? "1;0" : "0;1";
      return `${baseLine}
        <circle r="3.8" fill="${color}">
          <animateMotion dur="2.6s" repeatCount="indefinite" keyPoints="${keyPoints}" keyTimes="0;1" calcMode="linear">
            <mpath href="#${id}" />
          </animateMotion>
        </circle>`;
    }

    _renderProportionalRing(r, segments, fallbackColor) {
      const segs = segments.filter((s) => s.val > 0.05);
      if (segs.length === 0) {
        return `<circle r="${r}" fill="var(--card-background-color, #1e1e1e)" stroke="${fallbackColor}" stroke-width="3" />`;
      }
      const circ = 2 * Math.PI * r;
      const segTotal = segs.reduce((acc, s) => acc + s.val, 0);
      let offset = 0;
      const arcs = segs
        .map((s) => {
          const len = (s.val / segTotal) * circ;
          const dashOffset = -offset;
          offset += len;
          return `<circle r="${r}" fill="none" stroke="${s.color}" stroke-width="3.2" stroke-dasharray="${len.toFixed(2)} ${(circ - len).toFixed(2)}" stroke-dashoffset="${dashOffset.toFixed(2)}" transform="rotate(-90)" />`;
        })
        .join("");
      return `<circle r="${r}" fill="var(--card-background-color, #1e1e1e)" />${arcs}`;
    }

    _render() {
      if (!this.shadowRoot) return;
      const title = this._config.title || "Energy Distribution";
      const e = this._resolveEntities();

      const rawPv = this._periodEnergyKwh(e.pv);
      const rawImport = this._periodEnergyKwh(e.import);
      const rawExport = this._periodEnergyKwh(e.export);
      const rawCharge = e.charge ? this._periodEnergyKwh(e.charge) : null;
      const rawDischarge = e.discharge ? this._periodEnergyKwh(e.discharge) : null;
      const rawEv = e.ev ? this._periodEnergyKwh(e.ev) : null;

      const pvKwh = Math.max(0, rawPv ?? 0);
      const gridImportKwh = Math.max(0, rawImport ?? 0);
      const gridExportKwh = Math.max(0, rawExport ?? 0);
      const hasBattery = Boolean(
        (e.charge && rawCharge !== null) || (e.discharge && rawDischarge !== null)
      );
      const battChargeKwh = hasBattery ? Math.max(0, rawCharge ?? 0) : 0;
      const battDischargeKwh = hasBattery ? Math.max(0, rawDischarge ?? 0) : 0;
      const hasEv = Boolean(e.ev && rawEv !== null);
      const evKwh = hasEv ? Math.max(0, rawEv ?? 0) : 0;

      // DC-coupled energy balance across the selected period
      const pvToBatt = hasBattery ? Math.min(pvKwh, battChargeKwh) : 0;
      const pvAfterBatt = Math.max(0, pvKwh - pvToBatt);
      const pvToGrid = Math.min(pvAfterBatt, gridExportKwh);
      const pvToHome = Math.max(0, pvAfterBatt - pvToGrid);
      const battToGrid = hasBattery
        ? Math.min(battDischargeKwh, Math.max(0, gridExportKwh - pvToGrid))
        : 0;
      const battToHome = hasBattery ? Math.max(0, battDischargeKwh - battToGrid) : 0;
      const gridToBatt = hasBattery
        ? Math.min(gridImportKwh, Math.max(0, battChargeKwh - pvToBatt))
        : 0;
      const gridToHome = Math.max(0, gridImportKwh - gridToBatt);
      const homeKwh = Math.max(0, pvToHome + battToHome + gridToHome);

      const R = 44;
      const vbHeight = hasBattery ? 344 : 246;
      const paths = [
        this._flowPath("ed-pv-grid", "M 168 106 C 168 162 160 170 97 170", pvToGrid, COLORS.solar, false),
        this._flowPath("ed-pv-home", "M 192 106 C 192 162 200 170 263 170", pvToHome, COLORS.solar, false),
        this._flowPath("ed-grid-home", "M 98 178 L 262 178", gridToHome, COLORS.grid, false),
      ];
      if (hasBattery) {
        paths.push(
          this._flowPath("ed-pv-batt", "M 180 108 L 180 238", pvToBatt, COLORS.solar, false)
        );
        const gbReverse = battToGrid > gridToBatt && battToGrid > 0.05;
        const gbKwh = gbReverse ? battToGrid : gridToBatt;
        const gbColor = gbReverse ? COLORS.battery : COLORS.grid;
        paths.push(
          this._flowPath("ed-grid-batt", "M 97 186 C 160 186 168 194 168 240", gbKwh, gbColor, gbReverse)
        );
        paths.push(
          this._flowPath("ed-batt-home", "M 192 240 C 192 194 200 186 263 186", battToHome, COLORS.battery, false)
        );
      }
      if (hasEv) {
        paths.push(
          this._flowPath("ed-home-ev", "M 306 134 L 306 108", evKwh, COLORS.ev, false)
        );
      }

      const ICONS = {
        solar:
          "M12,7A5,5 0 0,1 17,12A5,5 0 0,1 12,17A5,5 0 0,1 7,12A5,5 0 0,1 12,7M12,9A3,3 0 0,0 9,12A3,3 0 0,0 12,15A3,3 0 0,0 15,12A3,3 0 0,0 12,9M12,2L14.39,5.42C13.65,5.15 12.84,5 12,5C11.16,5 10.35,5.15 9.61,5.42L12,2M3.34,7L7.5,6.65C6.9,7.16 6.36,7.78 5.94,8.5C5.5,9.24 5.25,10 5.11,10.79L3.34,7M3.36,17L5.12,13.23C5.26,14 5.53,14.78 5.95,15.5C6.37,16.24 6.91,16.86 7.5,17.37L3.36,17M20.65,7L18.88,10.77C18.74,10 18.47,9.23 18.05,8.5C17.63,7.78 17.1,7.15 16.5,6.64L20.65,7M20.64,17L16.5,17.36C17.09,16.85 17.62,16.22 18.04,15.5C18.46,14.77 18.73,14 18.87,13.21L20.64,17M12,22L9.59,18.56C10.33,18.83 11.14,19 12,19C12.82,19 13.63,18.83 14.37,18.56L12,22Z",
        grid:
          "M8.28,5.45L6.5,4.55L7.76,2H16.23L17.5,4.55L15.72,5.44L15,4H9L8.28,5.45M18.62,8H14.09L13.3,5H10.7L9.91,8H5.38L4.1,10.55L5.89,11.44L6.62,10H9.38L8.11,15H5.5V17H7.6L6.06,22H8.15L9.14,18.75L12,20.75L14.86,18.75L15.85,22H17.94L16.4,17H18.5V15H15.89L14.62,10H17.38L18.11,11.45L19.9,10.55L18.62,8M12,18.3L9.82,16.78L10.35,15H13.65L14.18,16.78L12,18.3M10.95,13L11.45,10H12.55L13.05,13H10.95Z",
        home: "M10,20V14H14V20H19V12H22L12,3L2,12H5V20H10Z",
        battery:
          "M16.67,4H15V2H9V4H7.33A1.33,1.33 0 0,0 6,5.33V20.67C6,21.4 6.6,22 7.33,22H16.67A1.33,1.33 0 0,0 18,20.67V5.33C18,4.6 17.4,4 16.67,4Z",
        ev: "M18.92,2C18.72,1.42 18.16,1 17.5,1H6.5C5.84,1 5.29,1.42 5.08,2L3,8V16C3,16.55 3.45,17 4,17H5C5.55,17 6,16.55 6,16V15H18V16C18,16.55 18.45,17 19,17H20C20.55,17 21,16.55 21,16V8L18.92,2M6.5,12C5.67,12 5,11.33 5,10.5C5,9.67 5.67,9 6.5,9C7.33,9 8,9.67 8,10.5C8,11.33 7.33,12 6.5,12M17.5,12C16.67,12 16,11.33 16,10.5C16,9.67 16.67,9 17.5,9C18.33,9 19,9.67 19,10.5C19,11.33 18.33,12 17.5,12M5,7L6.5,2.5H17.5L19,7H5M7,20H11V18L17,21H13V23L7,20Z",
      };

      const singleNode = (x, y, color, label, valText, entityId, iconKey, labelAbove = false, customRing = "") => {
        const labelY = labelAbove ? -51 : 59;
        const ring =
          customRing ||
          `<circle r="${R}" fill="var(--card-background-color, #1e1e1e)" stroke="${color}" stroke-width="3" />`;
        return `
          <g class="node" data-entity="${escapeHtml(entityId)}" transform="translate(${x}, ${y})">
            <text y="${labelY}" text-anchor="middle" class="n-lbl">${escapeHtml(label)}</text>
            ${ring}
            <g transform="translate(-11.4, -26) scale(0.95)">
              <path d="${ICONS[iconKey]}" fill="${color}" />
            </g>
            <text y="17" text-anchor="middle" class="n-val" fill="${color}">${escapeHtml(valText)}</text>
          </g>
        `;
      };

      const dualNode = (x, y, color, label, line1Text, line1Color, line2Text, line2Color, entityId, iconKey) => `
        <g class="node" data-entity="${escapeHtml(entityId)}" transform="translate(${x}, ${y})">
          <text y="59" text-anchor="middle" class="n-lbl">${escapeHtml(label)}</text>
          <circle r="${R}" fill="var(--card-background-color, #1e1e1e)" stroke="${color}" stroke-width="3" />
          <g transform="translate(-10.2, -31) scale(0.85)">
            <path d="${ICONS[iconKey]}" fill="${color}" />
          </g>
          <text y="8" text-anchor="middle" class="n-val-sm" fill="${line1Color}">${escapeHtml(line1Text)}</text>
          <text y="23" text-anchor="middle" class="n-val-sm" fill="${line2Color}">${escapeHtml(line2Text)}</text>
        </g>
      `;

      const homeRing = this._renderProportionalRing(
        R,
        [
          { val: pvToHome, color: COLORS.solar },
          { val: battToHome, color: COLORS.battery },
          { val: gridToHome, color: COLORS.grid },
        ],
        COLORS.home
      );

      const ranges = [
        { value: "day", label: "Day" },
        { value: "week", label: "Week" },
        { value: "month", label: "Month" },
        { value: "year", label: "Year" },
      ];

      this.shadowRoot.innerHTML = `
        <style>
          :host { display: block; height: 100%; }
          ha-card {
            height: 100%;
            box-sizing: border-box;
            padding: 12px 14px 10px;
            display: flex;
            flex-direction: column;
            gap: 6px;
          }
          .hdr {
            flex-shrink: 0;
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 8px;
          }
          .title {
            font-size: 1.05rem;
            font-weight: 500;
            color: var(--primary-text-color);
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
          }
          .range-sel {
            appearance: none;
            -webkit-appearance: none;
            background: var(--secondary-background-color, rgba(128,128,128,0.12));
            color: var(--primary-text-color);
            border: 1px solid var(--divider-color, rgba(128,128,128,0.28));
            border-radius: 8px;
            padding: 3px 22px 3px 9px;
            font: inherit;
            font-size: 0.76rem;
            font-weight: 500;
            cursor: pointer;
            background-image: linear-gradient(45deg, transparent 50%, var(--secondary-text-color) 50%), linear-gradient(135deg, var(--secondary-text-color) 50%, transparent 50%);
            background-position: calc(100% - 11px) 50%, calc(100% - 7px) 50%;
            background-size: 4px 4px, 4px 4px;
            background-repeat: no-repeat;
          }
          .range-sel:focus { outline: none; border-color: var(--primary-color, #5B84F6); }
          .flow-wrap {
            flex: 1 1 auto;
            min-height: 0;
            overflow: hidden;
            display: flex;
            align-items: center;
            justify-content: center;
          }
          svg.flow {
            width: 100%;
            height: 100%;
            max-width: 100%;
            max-height: 100%;
            display: block;
          }
          .node { cursor: pointer; }
          .node:hover circle { filter: brightness(1.08); }
          .n-val { font-size: 13px; font-weight: 700; font-variant-numeric: tabular-nums; }
          .n-val-sm { font-size: 11px; font-weight: 700; font-variant-numeric: tabular-nums; }
          .n-lbl { font-size: 11.5px; font-weight: 500; fill: var(--secondary-text-color); }
        </style>
        <ha-card>
          <div class="hdr">
            <div class="title">${escapeHtml(title)}</div>
            <select class="range-sel" id="range-sel" aria-label="Time period">
              ${ranges
                .map(
                  (r) =>
                    `<option value="${r.value}" ${this._range === r.value ? "selected" : ""}>${r.label}</option>`
                )
                .join("")}
            </select>
          </div>
          <div class="flow-wrap">
            <svg class="flow" viewBox="0 0 360 ${vbHeight}" preserveAspectRatio="xMidYMid meet" role="img" aria-label="${escapeHtml(title)}">
              ${paths.join("")}
              ${singleNode(180, 64, COLORS.solar, "Solar", rawPv !== null ? formatEnergy(pvKwh) : "--", e.pv, "solar", true)}
              ${dualNode(54, 178, COLORS.grid, "Grid", `←\u2009${rawExport !== null ? formatEnergy(gridExportKwh) : "--"}`, COLORS.gridExport, `→\u2009${rawImport !== null ? formatEnergy(gridImportKwh) : "--"}`, COLORS.grid, e.import, "grid")}
              ${singleNode(306, 178, COLORS.home, "Home", rawPv !== null || rawImport !== null ? formatEnergy(homeKwh) : "--", e.import, "home", false, homeRing)}
              ${hasBattery ? dualNode(180, 282, COLORS.battery, "Battery", `↓\u2009${rawCharge !== null ? formatEnergy(battChargeKwh) : "--"}`, COLORS.soc, `↑\u2009${rawDischarge !== null ? formatEnergy(battDischargeKwh) : "--"}`, COLORS.battery, e.discharge || e.charge, "battery") : ""}
              ${hasEv ? singleNode(306, 64, COLORS.ev, "EV", formatEnergy(evKwh), e.ev, "ev", true) : ""}
            </svg>
          </div>
        </ha-card>
      `;

      const sel = this.shadowRoot.getElementById("range-sel");
      if (sel) {
        sel.addEventListener("change", () => {
          this._range = sel.value;
          this._lastFetch = 0;
          this._fetchStats(true);
        });
      }
      this.shadowRoot.querySelectorAll("[data-entity]").forEach((el) => {
        const eid = el.getAttribute("data-entity");
        if (eid) {
          el.addEventListener("click", () => openMoreInfo(this, eid));
        }
      });
    }
  }

  /* ------------------------------------------------------------------ *
   * 10. Free Energy Window Card
   * ------------------------------------------------------------------ */

  function formatDurationHours(hours) {
    if (hours === null || hours === undefined || !Number.isFinite(hours) || hours <= 0) {
      return "";
    }
    const totalMins = Math.round(hours * 60);
    if (totalMins < 1) return "<1m";
    const h = Math.floor(totalMins / 60);
    const m = totalMins % 60;
    if (h === 0) return `${m}m`;
    if (m === 0) return `${h}h`;
    return `${h}h ${m}m`;
  }

  class SungrowFreeEnergyCard extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this._config = {};
      this._hass = null;
      this._lastSig = "";
    }

    static getStubConfig(hass) {
      return {
        title: "Free Energy Window",
        active_entity: findOptionalEntity(
          hass,
          DEFAULT_ENTITIES.freeEnergyActive,
          "_free_energy_active",
          "binary_sensor"
        ),
        used_entity: findOptionalEntity(
          hass,
          DEFAULT_ENTITIES.freeEnergyUsed,
          "_free_energy_used"
        ),
        remaining_entity: findOptionalEntity(
          hass,
          DEFAULT_ENTITIES.freeEnergyRemaining,
          "_free_energy_remaining"
        ),
        consumption_entity: findOptionalEntity(
          hass,
          [DEFAULT_ENTITIES.loadPower, DEFAULT_ENTITIES.loadPowerFallback],
          "_load_power"
        ),
        grid_import_entity: findOptionalEntity(
          hass,
          DEFAULT_ENTITIES.gridImportPower,
          "_active_import_from_grid"
        ),
        warning_threshold_kwh: 2,
      };
    }

    static getConfigForm() {
      return {
        schema: [
          { name: "title", selector: { text: {} } },
          { name: "active_entity", selector: { entity: { domain: "binary_sensor" } } },
          { name: "used_entity", selector: { entity: { domain: "sensor" } } },
          { name: "remaining_entity", selector: { entity: { domain: "sensor" } } },
          { name: "consumption_entity", selector: { entity: { domain: "sensor" } } },
          { name: "grid_import_entity", selector: { entity: { domain: "sensor" } } },
          {
            name: "warning_threshold_kwh",
            selector: {
              number: { min: 0, max: 100, step: 0.5, unit_of_measurement: "kWh", mode: "box" },
            },
          },
        ],
        computeLabel: (schema) => {
          const labels = {
            title: "Card title",
            active_entity: "Free energy active",
            used_entity: "Free energy used (kWh)",
            remaining_entity: "Free energy remaining (kWh)",
            consumption_entity: "Active consumption (W / kW)",
            grid_import_entity: "Grid import power (W / kW)",
            warning_threshold_kwh: "Near-cap warning threshold (kWh)",
          };
          return labels[schema.name] || schema.name;
        },
      };
    }

    setConfig(config) {
      this._config = { ...(config || {}) };
      this._lastSig = "";
      this._render();
    }

    _resolve() {
      const cfg = this._config;
      return {
        active:
          cfg.active_entity ||
          findOptionalEntity(
            this._hass,
            DEFAULT_ENTITIES.freeEnergyActive,
            "_free_energy_active",
            "binary_sensor"
          ),
        used:
          cfg.used_entity ||
          findOptionalEntity(
            this._hass,
            DEFAULT_ENTITIES.freeEnergyUsed,
            "_free_energy_used"
          ),
        remaining:
          cfg.remaining_entity ||
          findOptionalEntity(
            this._hass,
            DEFAULT_ENTITIES.freeEnergyRemaining,
            "_free_energy_remaining"
          ),
        consumption:
          cfg.consumption_entity ||
          findOptionalEntity(
            this._hass,
            [DEFAULT_ENTITIES.loadPower, DEFAULT_ENTITIES.loadPowerFallback],
            "_load_power"
          ),
        gridImport:
          cfg.grid_import_entity ||
          findOptionalEntity(
            this._hass,
            DEFAULT_ENTITIES.gridImportPower,
            "_active_import_from_grid"
          ),
      };
    }

    set hass(hass) {
      this._hass = hass;
      const e = this._resolve();
      const activeAttrs =
        (e.active && hass?.states?.[e.active]?.attributes) ||
        (e.used && hass?.states?.[e.used]?.attributes) ||
        (e.remaining && hass?.states?.[e.remaining]?.attributes);
      const sig =
        Object.values(e)
          .map((id) => `${id}:${id && hass?.states?.[id] ? hass.states[id].state : ""}`)
          .join("|") +
        `|${activeAttrs?.window_start || ""}|${activeAttrs?.window_end || ""}|${activeAttrs?.cap_kwh ?? ""}|${activeAttrs?.cap_reached ?? ""}`;
      if (sig !== this._lastSig) {
        this._lastSig = sig;
        this._render();
      }
    }

    getCardSize() {
      return 4;
    }

    getGridOptions() {
      return { rows: 4, columns: 6, min_rows: 3, min_columns: 6 };
    }

    _render() {
      if (!this.shadowRoot) return;
      const title = this._config.title || "Free Energy Window";
      const warnThreshold =
        typeof this._config.warning_threshold_kwh === "number" &&
        Number.isFinite(this._config.warning_threshold_kwh)
          ? Math.max(0, this._config.warning_threshold_kwh)
          : 2.0;
      const e = this._resolve();

      const activeState = e.active && this._hass?.states?.[e.active]?.state;
      const isActive = activeState === "on";
      const attrs =
        (e.active && this._hass?.states?.[e.active]?.attributes) ||
        (e.used && this._hass?.states?.[e.used]?.attributes) ||
        (e.remaining && this._hass?.states?.[e.remaining]?.attributes) ||
        {};

      const usedVal = getNumericState(this._hass, e.used);
      const remVal = getNumericState(this._hass, e.remaining);
      const loadW = getPowerWatts(this._hass, e.consumption);
      const importW = getPowerWatts(this._hass, e.gridImport);

      const windowStart = attrs.window_start || "";
      const windowEnd = attrs.window_end || "";
      const windowLabel = windowStart && windowEnd ? `${windowStart}–${windowEnd}` : "";

      let capKwh = typeof attrs.cap_kwh === "number" && attrs.cap_kwh > 0 ? attrs.cap_kwh : null;
      if (capKwh === null && usedVal !== null && remVal !== null && usedVal + remVal > 0) {
        capKwh = usedVal + remVal;
      }

      const capReached =
        Boolean(attrs.cap_reached) ||
        (capKwh !== null && remVal !== null && remVal <= 0.001 && (usedVal ?? 0) > 0);
      const isNearCap =
        !capReached &&
        capKwh !== null &&
        remVal !== null &&
        warnThreshold > 0 &&
        remVal <= warnThreshold;

      const hasFreeEntities = Boolean(e.active || e.used || e.remaining);
      const pctUsed =
        capKwh !== null && usedVal !== null
          ? Math.max(0, Math.min(100, (usedVal / capKwh) * 100))
          : null;

      let hoursToCap = null;
      if (isActive && capKwh !== null && remVal !== null && remVal > 0 && importW !== null && importW >= 100) {
        hoursToCap = remVal / (importW / 1000);
      }
      const paceLabel = hoursToCap !== null ? `~${formatDurationHours(hoursToCap)} to cap` : "";

      let badgeText = "Standby";
      let badgeCls = "badge";
      if (capReached) {
        badgeText = "Cap reached";
        badgeCls = "badge warn";
      } else if (isActive && isNearCap) {
        badgeText = windowLabel ? `Near cap · ${windowLabel}` : "Near cap";
        badgeCls = "badge warn";
      } else if (isActive) {
        badgeText = windowLabel ? `Active · ${windowLabel}` : "Active";
        badgeCls = "badge active";
      } else if (windowLabel) {
        badgeText = `Standby · ${windowLabel}`;
      }

      let progressHtml = "";
      if (hasFreeEntities && capKwh !== null && pctUsed !== null) {
        const fillColor = capReached || isNearCap ? COLORS.solar : COLORS.soc;
        const rightMeta = paceLabel || (capReached ? "Cap reached" : windowLabel || "");
        progressHtml = `
          <div class="cap-bar-wrap" title="Used ${usedVal.toFixed(1)} of ${capKwh.toFixed(1)} kWh (${Math.round(pctUsed)}%)">
            <div class="cap-bar-bg">
              <div class="cap-bar-fill" style="width:${pctUsed.toFixed(1)}%;background:${fillColor};"></div>
            </div>
            <div class="cap-bar-meta">
              <span>${usedVal.toFixed(1)} / ${capKwh.toFixed(1)} kWh (${Math.round(pctUsed)}%)</span>
              <span class="${capReached || isNearCap ? "warn-txt" : ""}">${escapeHtml(rightMeta)}</span>
            </div>
          </div>
        `;
      }

      const usedSub = capKwh !== null ? `of ${capKwh.toFixed(1)} kWh cap` : "today";
      const remValText =
        remVal !== null
          ? `${remVal.toFixed(1)}<span class="u">kWh</span>`
          : capKwh === null && hasFreeEntities
            ? "Unlimited"
            : "--";
      const remSub = capReached
        ? "cap reached"
        : pctUsed !== null
          ? `${Math.max(0, Math.round(100 - pctUsed))}% left`
          : windowLabel || "";
      const remColor = capReached || isNearCap ? COLORS.solar : COLORS.soc;
      const fastDrain = hoursToCap !== null && hoursToCap < 1.0;
      const importBarColor = fastDrain ? COLORS.solar : COLORS.grid;
      const importSub = paceLabel || (isActive ? "counts to cap" : "outside window");

      const bodyHtml = !hasFreeEntities
        ? `<div class="empty">Enable <strong>Free-energy window tracker</strong> in Sungrow EMS Configure options to populate this card.</div>`
        : `
          ${progressHtml}
          <div class="grid">
            <div class="tile" data-entity="${escapeHtml(e.used)}">
              <div class="bar" style="background:${COLORS.soc}"></div>
              <div class="tile-body">
                <div class="lbl">Used</div>
                <div class="val">${usedVal !== null ? `${usedVal.toFixed(1)}<span class="u">kWh</span>` : "--"}</div>
                <div class="sub">${escapeHtml(usedSub)}</div>
              </div>
            </div>
            <div class="tile" data-entity="${escapeHtml(e.remaining || e.active)}">
              <div class="bar" style="background:${remColor}"></div>
              <div class="tile-body">
                <div class="lbl">Remaining</div>
                <div class="val ${capReached || isNearCap ? "warn-txt" : "ok-txt"}">${remValText}</div>
                ${remSub ? `<div class="sub">${escapeHtml(remSub)}</div>` : ""}
              </div>
            </div>
            <div class="tile" data-entity="${escapeHtml(e.consumption)}">
              <div class="bar" style="background:${COLORS.home}"></div>
              <div class="tile-body">
                <div class="lbl">Active consumption</div>
                <div class="val">${formatPower(loadW)}</div>
                <div class="sub">house load</div>
              </div>
            </div>
            <div class="tile" data-entity="${escapeHtml(e.gridImport)}">
              <div class="bar" style="background:${importBarColor}"></div>
              <div class="tile-body">
                <div class="lbl">Grid import</div>
                <div class="val ${fastDrain ? "warn-txt" : ""}">${formatPower(importW)}</div>
                <div class="sub">${escapeHtml(importSub)}</div>
              </div>
            </div>
          </div>
        `;

      this.shadowRoot.innerHTML = `
        <style>
          :host { display: block; height: 100%; }
          ha-card {
            height: 100%;
            box-sizing: border-box;
            padding: 16px;
            display: flex;
            flex-direction: column;
            gap: 10px;
          }
          .hdr {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 8px;
          }
          .title {
            font-size: 1.05rem;
            font-weight: 500;
            color: var(--primary-text-color);
          }
          .badge {
            font-size: 0.72rem;
            font-weight: 600;
            padding: 2px 8px;
            border-radius: 999px;
            color: var(--secondary-text-color);
            background: rgba(148, 163, 184, 0.16);
            white-space: nowrap;
            cursor: pointer;
          }
          .badge.active {
            color: ${COLORS.soc};
            background: rgba(45, 212, 191, 0.16);
          }
          .badge.warn {
            color: ${COLORS.solar};
            background: rgba(245, 147, 34, 0.16);
          }
          .cap-bar-wrap {
            display: flex;
            flex-direction: column;
            gap: 4px;
          }
          .cap-bar-bg {
            position: relative;
            height: 8px;
            border-radius: 999px;
            background: var(--divider-color, rgba(128,128,128,0.22));
            overflow: hidden;
          }
          .cap-bar-fill {
            height: 100%;
            border-radius: 999px;
            transition: width 0.3s ease;
          }
          .cap-bar-meta {
            display: flex;
            justify-content: space-between;
            gap: 8px;
            font-size: 0.73rem;
            color: var(--secondary-text-color);
            font-variant-numeric: tabular-nums;
          }
          .grid {
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 10px 14px;
            flex: 1;
            align-content: center;
          }
          .tile {
            display: flex;
            align-items: stretch;
            gap: 8px;
            cursor: pointer;
            padding: 4px 2px;
            border-radius: 6px;
          }
          .tile:hover { background: var(--secondary-background-color, rgba(128,128,128,0.08)); }
          .bar { width: 4px; border-radius: 2px; flex-shrink: 0; }
          .tile-body { min-width: 0; }
          .lbl {
            font-size: 0.76rem;
            color: var(--secondary-text-color);
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
          }
          .val {
            font-size: 1.05rem;
            font-weight: 700;
            color: var(--primary-text-color);
            font-variant-numeric: tabular-nums;
            line-height: 1.25;
            white-space: nowrap;
          }
          .val.ok-txt { color: ${COLORS.soc}; }
          .val.warn-txt, .warn-txt { color: ${COLORS.solar}; }
          .u {
            font-size: 0.72rem;
            font-weight: 500;
            color: var(--secondary-text-color);
            margin-left: 3px;
          }
          .sub {
            font-size: 0.7rem;
            color: var(--secondary-text-color);
            font-variant-numeric: tabular-nums;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
          }
          .empty {
            font-size: 0.85rem;
            color: var(--secondary-text-color);
            line-height: 1.45;
          }
        </style>
        <ha-card>
          <div class="hdr">
            <div class="title">${escapeHtml(title)}</div>
            ${hasFreeEntities ? `<div class="${badgeCls}" data-entity="${escapeHtml(e.active)}">${escapeHtml(badgeText)}</div>` : ""}
          </div>
          ${bodyHtml}
        </ha-card>
      `;

      this.shadowRoot.querySelectorAll("[data-entity]").forEach((el) => {
        const eid = el.getAttribute("data-entity");
        if (eid) {
          el.addEventListener("click", () => openMoreInfo(this, eid));
        }
      });
    }
  }

  /* ------------------------------------------------------------------ *
   * Card 11: Phase Loads (Three-Phase Live Power & Daily Energy)
   * ------------------------------------------------------------------ */

  class SungrowPhaseLoadsCard extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this._config = {};
      this._hass = null;
      this._lastSig = "";
    }

    static getStubConfig(hass) {
      const cfg = {
        title: "Phase Loads",
        phase_a_power_entity: findOptionalEntity(
          hass,
          DEFAULT_ENTITIES.backupPhaseAPower,
          "_backup_phase_a_power"
        ),
        phase_b_power_entity: findOptionalEntity(
          hass,
          DEFAULT_ENTITIES.backupPhaseBPower,
          "_backup_phase_b_power"
        ),
        phase_c_power_entity: findOptionalEntity(
          hass,
          DEFAULT_ENTITIES.backupPhaseCPower,
          "_backup_phase_c_power"
        ),
        phase_a_energy_entity: findOptionalEntity(
          hass,
          DEFAULT_ENTITIES.dailyBackupPhaseAEnergy,
          "_daily_backup_phase_a_energy"
        ),
        phase_b_energy_entity: findOptionalEntity(
          hass,
          DEFAULT_ENTITIES.dailyBackupPhaseBEnergy,
          "_daily_backup_phase_b_energy"
        ),
        phase_c_energy_entity: findOptionalEntity(
          hass,
          DEFAULT_ENTITIES.dailyBackupPhaseCEnergy,
          "_daily_backup_phase_c_energy"
        ),
      };
      const evEntity = findOptionalEntity(
        hass,
        [DEFAULT_ENTITIES.ac22Power, DEFAULT_ENTITIES.evPower],
        "_charging_power"
      );
      if (evEntity) cfg.ev_power_entity = evEntity;
      return cfg;
    }

    static getConfigForm() {
      return {
        schema: [
          { name: "title", selector: { text: {} } },
          { name: "exclude_ev", selector: { boolean: {} } },
          { name: "phase_a_label", selector: { text: {} } },
          { name: "phase_b_label", selector: { text: {} } },
          { name: "phase_c_label", selector: { text: {} } },
          { name: "phase_a_power_entity", selector: { entity: { domain: "sensor" } } },
          { name: "phase_b_power_entity", selector: { entity: { domain: "sensor" } } },
          { name: "phase_c_power_entity", selector: { entity: { domain: "sensor" } } },
          { name: "phase_a_energy_entity", selector: { entity: { domain: "sensor" } } },
          { name: "phase_b_energy_entity", selector: { entity: { domain: "sensor" } } },
          { name: "phase_c_energy_entity", selector: { entity: { domain: "sensor" } } },
          { name: "ev_power_entity", selector: { entity: { domain: "sensor" } } },
        ],
        computeLabel: (schema) => {
          const labels = {
            title: "Card title",
            exclude_ev: "Show house load excluding 3-phase EV as primary power",
            phase_a_label: "Phase A label (optional)",
            phase_b_label: "Phase B label (optional)",
            phase_c_label: "Phase C label (optional)",
            phase_a_power_entity: "Phase A power entity",
            phase_b_power_entity: "Phase B power entity",
            phase_c_power_entity: "Phase C power entity",
            phase_a_energy_entity: "Phase A daily energy entity (optional)",
            phase_b_energy_entity: "Phase B daily energy entity (optional)",
            phase_c_energy_entity: "Phase C daily energy entity (optional)",
            ev_power_entity: "EV charger power entity (optional)",
          };
          return labels[schema.name] || schema.name;
        },
      };
    }

    setConfig(config) {
      this._config = { ...(config || {}) };
      this._lastSig = "";
      this._render();
    }

    _resolve() {
      const cfg = this._config;
      const excludeEv = Boolean(cfg.exclude_ev);
      const houseA = findOptionalEntity(
        this._hass,
        DEFAULT_ENTITIES.backupPhaseAHousePower,
        "_backup_phase_a_house_power"
      );
      const houseB = findOptionalEntity(
        this._hass,
        DEFAULT_ENTITIES.backupPhaseBHousePower,
        "_backup_phase_b_house_power"
      );
      const houseC = findOptionalEntity(
        this._hass,
        DEFAULT_ENTITIES.backupPhaseCHousePower,
        "_backup_phase_c_house_power"
      );
      const rawA =
        cfg.phase_a_power_entity ||
        findOptionalEntity(
          this._hass,
          DEFAULT_ENTITIES.backupPhaseAPower,
          "_backup_phase_a_power"
        );
      const rawB =
        cfg.phase_b_power_entity ||
        findOptionalEntity(
          this._hass,
          DEFAULT_ENTITIES.backupPhaseBPower,
          "_backup_phase_b_power"
        );
      const rawC =
        cfg.phase_c_power_entity ||
        findOptionalEntity(
          this._hass,
          DEFAULT_ENTITIES.backupPhaseCPower,
          "_backup_phase_c_power"
        );
      const isDefaultRaw = (id, def, suffix) =>
        !id || id === def || id.endsWith(suffix);
      const powerA =
        excludeEv && houseA && isDefaultRaw(cfg.phase_a_power_entity, DEFAULT_ENTITIES.backupPhaseAPower, "_backup_phase_a_power")
          ? houseA
          : rawA;
      const powerB =
        excludeEv && houseB && isDefaultRaw(cfg.phase_b_power_entity, DEFAULT_ENTITIES.backupPhaseBPower, "_backup_phase_b_power")
          ? houseB
          : rawB;
      const powerC =
        excludeEv && houseC && isDefaultRaw(cfg.phase_c_power_entity, DEFAULT_ENTITIES.backupPhaseCPower, "_backup_phase_c_power")
          ? houseC
          : rawC;
      const energyA =
        cfg.phase_a_energy_entity ||
        findOptionalEntity(
          this._hass,
          DEFAULT_ENTITIES.dailyBackupPhaseAEnergy,
          "_daily_backup_phase_a_energy"
        );
      const energyB =
        cfg.phase_b_energy_entity ||
        findOptionalEntity(
          this._hass,
          DEFAULT_ENTITIES.dailyBackupPhaseBEnergy,
          "_daily_backup_phase_b_energy"
        );
      const energyC =
        cfg.phase_c_energy_entity ||
        findOptionalEntity(
          this._hass,
          DEFAULT_ENTITIES.dailyBackupPhaseCEnergy,
          "_daily_backup_phase_c_energy"
        );
      const evPower =
        cfg.ev_power_entity ||
        findOptionalEntity(
          this._hass,
          [DEFAULT_ENTITIES.ac22Power, DEFAULT_ENTITIES.evPower],
          "_charging_power"
        );
      return {
        excludeEv,
        powerA,
        powerB,
        powerC,
        houseA,
        houseB,
        houseC,
        energyA,
        energyB,
        energyC,
        evPower,
      };
    }

    set hass(hass) {
      this._hass = hass;
      const e = this._resolve();
      const ids = [
        e.powerA,
        e.powerB,
        e.powerC,
        e.houseA,
        e.houseB,
        e.houseC,
        e.energyA,
        e.energyB,
        e.energyC,
        e.evPower,
      ];
      const sig =
        ids
          .map((id) => `${id}:${id && hass?.states?.[id] ? hass.states[id].state : ""}`)
          .join("|") +
        `|${this._config.exclude_ev ? 1 : 0}|${this._config.phase_a_label || ""}|${
          this._config.phase_b_label || ""
        }|${this._config.phase_c_label || ""}`;
      if (sig !== this._lastSig) {
        this._lastSig = sig;
        this._render();
      }
    }

    getCardSize() {
      return 4;
    }

    getGridOptions() {
      return {
        rows: 4,
        columns: 6,
        min_rows: 3,
        min_columns: 6,
      };
    }

    _render() {
      if (!this.shadowRoot) return;
      const cfg = this._config;
      const title = cfg.title || "Phase Loads";
      const e = this._resolve();

      const evW = e.evPower ? getPowerWatts(this._hass, e.evPower) : null;
      const evActive = evW !== null && evW >= 50;

      const phases = [
        {
          key: "a",
          label: cfg.phase_a_label || "Phase A",
          color: COLORS.solar,
          powerEntity: e.powerA,
          houseEntity: e.houseA,
          energyEntity: e.energyA,
        },
        {
          key: "b",
          label: cfg.phase_b_label || "Phase B",
          color: COLORS.grid,
          powerEntity: e.powerB,
          houseEntity: e.houseB,
          energyEntity: e.energyB,
        },
        {
          key: "c",
          label: cfg.phase_c_label || "Phase C",
          color: COLORS.soc,
          powerEntity: e.powerC,
          houseEntity: e.houseC,
          energyEntity: e.energyC,
        },
      ].map((p) => {
        const powerW = p.powerEntity ? getPowerWatts(this._hass, p.powerEntity) : null;
        const houseW = p.houseEntity ? getPowerWatts(this._hass, p.houseEntity) : null;
        const energyKwh = p.energyEntity ? getEnergyKwh(this._hass, p.energyEntity) : null;
        return { ...p, powerW, houseW, energyKwh };
      });

      const hasAnyPower = phases.some((p) => p.powerW !== null);
      const hasAnyEnergy = phases.some((p) => p.energyKwh !== null);
      const totalPowerW = hasAnyPower
        ? phases.reduce((sum, p) => sum + Math.max(p.powerW ?? 0, 0), 0)
        : null;
      const totalEnergyKwh = hasAnyEnergy
        ? phases.reduce((sum, p) => sum + Math.max(p.energyKwh ?? 0, 0), 0)
        : null;

      let bodyHtml = "";
      if (!hasAnyPower && !hasAnyEnergy) {
        bodyHtml = `
          <div class="empty">
            No three-phase backup load sensors found. Enable the inverter's Backup phase A/B/C
            power and energy sensors, or select them in the card editor.
          </div>
        `;
      } else {
        const barSegments = phases
          .map((p) => {
            const pct =
              totalPowerW && totalPowerW > 0 && p.powerW !== null
                ? (Math.max(p.powerW, 0) / totalPowerW) * 100
                : 0;
            return `<div class="seg" style="width:${pct.toFixed(1)}%;background:${p.color};" title="${escapeHtml(
              p.label
            )}: ${escapeHtml(formatPower(p.powerW))} (${Math.round(pct)}%)"></div>`;
          })
          .join("");

        const rowsHtml = phases
          .map((p) => {
            const livePct =
              totalPowerW && totalPowerW > 0 && p.powerW !== null
                ? Math.round((Math.max(p.powerW, 0) / totalPowerW) * 100)
                : null;
            const energyPct =
              totalEnergyKwh && totalEnergyKwh > 0 && p.energyKwh !== null
                ? Math.round((Math.max(p.energyKwh, 0) / totalEnergyKwh) * 100)
                : null;
            const subHouse =
              !e.excludeEv &&
              evActive &&
              p.houseW !== null &&
              p.powerW !== null &&
              Math.abs(p.powerW - p.houseW) >= 50
                ? `<div class="sub">House: ${escapeHtml(formatPower(p.houseW))}</div>`
                : "";
            const energyBlock =
              p.energyKwh !== null
                ? `
                  <div class="energy" data-entity="${escapeHtml(p.energyEntity)}">
                    <div class="energy-val">${escapeHtml(formatEnergy(p.energyKwh))}</div>
                    <div class="sub">${energyPct !== null ? `${energyPct}% today` : "today"}</div>
                  </div>
                `
                : "";
            return `
              <div class="row">
                <div class="row-main" data-entity="${escapeHtml(p.powerEntity)}">
                  <span class="dot" style="background:${p.color};"></span>
                  <div class="row-lbl">
                    <div class="lbl">${escapeHtml(p.label)}</div>
                    <div class="sub">${livePct !== null ? `${livePct}% of live load` : ""}</div>
                  </div>
                  <div class="row-pwr">
                    <div class="val">${escapeHtml(formatPower(p.powerW))}</div>
                    ${subHouse}
                  </div>
                </div>
                ${energyBlock}
              </div>
            `;
          })
          .join("");

        const footerNote = evActive
          ? `<div class="foot">EV charging: ${escapeHtml(formatPower(evW))}${
              e.excludeEv ? " (excluded above)" : ""
            }</div>`
          : "";

        bodyHtml = `
          <div class="bar-wrap">
            <div class="bar-bg">${barSegments}</div>
          </div>
          <div class="rows">${rowsHtml}</div>
          ${footerNote}
        `;
      }

      const hdrBadges = [
        totalPowerW !== null
          ? `<span class="badge">${escapeHtml(formatPower(totalPowerW))}</span>`
          : "",
        totalEnergyKwh !== null
          ? `<span class="badge muted">${escapeHtml(formatEnergy(totalEnergyKwh))} today</span>`
          : "",
      ]
        .filter(Boolean)
        .join("");

      this.shadowRoot.innerHTML = `
        <style>
          :host { display: block; height: 100%; }
          ha-card {
            height: 100%;
            box-sizing: border-box;
            padding: 14px 16px;
            display: flex;
            flex-direction: column;
            gap: 10px;
          }
          .hdr {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 8px;
          }
          .title {
            font-size: 0.95rem;
            font-weight: 600;
            color: var(--primary-text-color);
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
          }
          .badges {
            display: flex;
            align-items: center;
            gap: 6px;
            flex-shrink: 0;
          }
          .badge {
            font-size: 0.72rem;
            font-weight: 600;
            padding: 2px 8px;
            border-radius: 999px;
            color: var(--primary-text-color);
            background: rgba(148, 163, 184, 0.18);
            font-variant-numeric: tabular-nums;
            white-space: nowrap;
          }
          .badge.muted {
            color: var(--secondary-text-color);
          }
          .bar-wrap {
            display: flex;
            flex-direction: column;
          }
          .bar-bg {
            display: flex;
            height: 8px;
            border-radius: 999px;
            background: var(--divider-color, rgba(128,128,128,0.22));
            overflow: hidden;
            gap: 2px;
          }
          .seg {
            height: 100%;
            transition: width 0.3s ease;
          }
          .rows {
            display: flex;
            flex-direction: column;
            gap: 6px;
            flex: 1;
            justify-content: center;
          }
          .row {
            display: flex;
            align-items: center;
            gap: 10px;
          }
          .row-main {
            display: flex;
            align-items: center;
            gap: 8px;
            flex: 1;
            min-width: 0;
            padding: 4px 6px;
            border-radius: 6px;
            cursor: pointer;
          }
          .row-main:hover, .energy:hover {
            background: var(--secondary-background-color, rgba(128,128,128,0.08));
          }
          .dot {
            width: 8px;
            height: 8px;
            border-radius: 50%;
            flex-shrink: 0;
          }
          .row-lbl {
            flex: 1;
            min-width: 0;
          }
          .lbl {
            font-size: 0.82rem;
            font-weight: 500;
            color: var(--primary-text-color);
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
          }
          .row-pwr {
            text-align: right;
            flex-shrink: 0;
          }
          .val {
            font-size: 0.95rem;
            font-weight: 700;
            color: var(--primary-text-color);
            font-variant-numeric: tabular-nums;
            white-space: nowrap;
          }
          .energy {
            text-align: right;
            flex-shrink: 0;
            min-width: 72px;
            padding: 4px 6px;
            border-radius: 6px;
            cursor: pointer;
            border-left: 1px solid var(--divider-color, rgba(128,128,128,0.18));
          }
          .energy-val {
            font-size: 0.85rem;
            font-weight: 600;
            color: var(--primary-text-color);
            font-variant-numeric: tabular-nums;
            white-space: nowrap;
          }
          .sub {
            font-size: 0.7rem;
            color: var(--secondary-text-color);
            font-variant-numeric: tabular-nums;
            white-space: nowrap;
          }
          .foot {
            font-size: 0.72rem;
            color: ${COLORS.ev};
            font-variant-numeric: tabular-nums;
          }
          .empty {
            font-size: 0.85rem;
            color: var(--secondary-text-color);
            line-height: 1.45;
          }
        </style>
        <ha-card>
          <div class="hdr">
            <div class="title">${escapeHtml(title)}</div>
            <div class="badges">${hdrBadges}</div>
          </div>
          ${bodyHtml}
        </ha-card>
      `;

      this.shadowRoot.querySelectorAll("[data-entity]").forEach((el) => {
        const eid = el.getAttribute("data-entity");
        if (eid) {
          el.addEventListener("click", (ev) => {
            ev.stopPropagation();
            openMoreInfo(this, eid);
          });
        }
      });
    }
  }

  /* ------------------------------------------------------------------ *
   * Register custom elements and Home Assistant card picker metadata
   * ------------------------------------------------------------------ */

  const CARDS = [
    {
      type: "sungrow-ems-solar-distribution-card",
      cls: SungrowSolarDistributionCard,
      name: "Sungrow EMS: Solar Distribution",
      description: "Donut chart showing how today's PV generation was split across home, battery, and grid export.",
    },
    {
      type: "sungrow-ems-self-sufficiency-card",
      cls: SungrowSelfSufficiencyCard,
      name: "Sungrow EMS: Self Sufficiency",
      description: "Donut chart showing today's self-sufficient versus grid-purchased home energy percentage.",
    },
    {
      type: "sungrow-ems-daily-overview-card",
      cls: SungrowDailyOverviewCard,
      name: "Sungrow EMS: Daily Overview",
      description: "Two-column daily energy summary grid styled after Sungrow iSolarCloud.",
    },
    {
      type: "sungrow-ems-energy-analysis-card",
      cls: SungrowEnergyAnalysisCard,
      name: "Sungrow EMS: Energy Analysis",
      description: "Daily 00:00–24:00 power chart for solar, home, grid, battery, and optional EV charger / SoC.",
    },
    {
      type: "sungrow-ems-power-flow-card",
      cls: SungrowPowerFlowCard,
      name: "Sungrow EMS: Live Power Flow",
      description: "Animated SVG live power flow diagram for solar, grid, home, battery, and optional EV with battery status footer.",
    },
    {
      type: "sungrow-ems-energy-bar-card",
      cls: SungrowEnergyBarCard,
      name: "Sungrow EMS: Energy Bar Chart",
      description: "Day, Week, Month, and Year stacked energy bar chart using Home Assistant recorder statistics with optional net cost summary.",
    },
    {
      type: "sungrow-ems-cost-card",
      cls: SungrowCostCard,
      name: "Sungrow EMS: Electricity Cost",
      description: "Compact summary card for current electricity price, feed-in tariff, today's net cost, and yesterday's net cost.",
    },
    {
      type: "sungrow-ems-planner-card",
      cls: SungrowPlannerCard,
      name: "Sungrow EMS: Overnight Planner",
      description: "Compact summary card for predicted overnight load, required SoC, exportable battery surplus, and estimated sunrise SoC.",
    },
    {
      type: "sungrow-ems-energy-distribution-card",
      cls: SungrowEnergyDistributionCard,
      name: "Sungrow EMS: Energy Distribution",
      description: "Period energy distribution flow diagram (Day, Week, Month, Year) for solar, grid, battery, home, and optional EV.",
    },
    {
      type: "sungrow-ems-free-energy-card",
      cls: SungrowFreeEnergyCard,
      name: "Sungrow EMS: Free Energy Window",
      description: "Compact free-energy / capped off-peak window tracker showing used/remaining kWh, active house consumption, live grid import, and estimated time to cap.",
    },
    {
      type: "sungrow-ems-phase-loads-card",
      cls: SungrowPhaseLoadsCard,
      name: "Sungrow EMS: Phase Loads",
      description: "Three-phase live house load and daily energy breakdown with custom phase labels and optional 3-phase EV charger exclusion.",
    },
  ];

  window.customCards = window.customCards || [];
  for (const card of CARDS) {
    if (!customElements.get(card.type)) {
      customElements.define(card.type, card.cls);
    }
    if (!window.customCards.some((c) => c.type === card.type)) {
      window.customCards.push({
        type: card.type,
        name: card.name,
        description: card.description,
        preview: true,
        documentationURL: "https://github.com/Maximo101/sungrow_ems",
      });
    }
  }
})();
