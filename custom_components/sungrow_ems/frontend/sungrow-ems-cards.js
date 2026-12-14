/**
 * Sungrow EMS — Built-in Lovelace Cards
 *
 * Self-contained, zero-dependency Web Components registered automatically by
 * the Sungrow EMS Home Assistant integration:
 *   1. custom:sungrow-ems-solar-distribution-card  (Donut: Solar Distribution)
 *   2. custom:sungrow-ems-self-sufficiency-card    (Donut: Self Sufficiency)
 *   3. custom:sungrow-ems-daily-overview-card      (2-column Daily Overview grid)
 *   4. custom:sungrow-ems-energy-analysis-card     (00:00-24:00 Power Chart)
 */

(() => {
  "use strict";

  const COLORS = {
    solar: "#F59322",     // Warm orange (PV generation / Self-sufficient)
    home: "#EAB308",      // Golden yellow (Home usage / PV to home)
    battery: "#2EB872",   // Emerald green (Battery charge / discharge / PV to battery)
    grid: "#5B84F6",      // Cornflower blue (Grid import / export / Purchased)
    ev: "#A855F7",        // Purple (EV charger / auxiliary)
    soc: "#2DD4BF",       // Teal (Battery SoC)
    tariffIn: "#B8956A",  // Warm tan (Consumption tariff, optional)
    tariffOut: "#2BB6C6", // Cyan (Feed-in tariff, optional)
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
    evPower: "sensor.sungrow_ems_ihomemanager_ev_charger_power",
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
      .replace(/"/g, "&quot;");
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
        .map((it) => `${it.entity}:${getNumericState(hass, it.entity)}:${it.color}:${it.label}`)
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
        const num = getNumericState(this._hass, it.entity);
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
        svgSlices = `<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="${only.color}" stroke-width="${strokeWidth}" class="slice" data-index="${only.idx}" data-entity="${escapeHtml(only.entity)}"><title>${escapeHtml(only.displayLabel)}: ${pct}%</title></circle>`;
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
            svgSlices += `<path d="${pathD}" fill="none" stroke="${slice.color}" stroke-width="${strokeWidth}" class="slice" data-index="${slice.idx}" data-entity="${escapeHtml(slice.entity)}"><title>${escapeHtml(slice.displayLabel)}: ${pct}%</title></path>`;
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
          return `
            <div class="stat" data-index="${idx}" data-entity="${escapeHtml(v.entity)}" title="${escapeHtml(v.displayLabel)}">
              <div class="stat-value" style="color:${v.color}">
                <span class="num">${numStr}</span><span class="unit">%</span>
              </div>
              <div class="stat-label">
                <span class="dot" style="background:${v.color}"></span>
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
          { name: "self_sufficient_label", selector: { text: {} } },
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
            self_sufficient_label: "Self-sufficient label (optional)",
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
      return [
        {
          entity:
            cfg.self_sufficient_entity ||
            findEntity(
              this._hass,
              DEFAULT_ENTITIES.selfSufficientPct,
              "_self_sufficient_percentage"
            ),
          label: cfg.self_sufficient_label || "Self-sufficient",
          fallbackLabel: "Self-sufficient",
          color: cfg.self_sufficient_color || COLORS.solar,
        },
        {
          entity:
            cfg.purchased_entity ||
            findEntity(
              this._hass,
              DEFAULT_ENTITIES.purchasedPct,
              "_purchased_percentage"
            ),
          label: cfg.purchased_label || "Purchased",
          fallbackLabel: "Purchased",
          color: cfg.purchased_color || COLORS.grid,
        },
      ];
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
          { name: "feed_in_tariff_entity", selector: { entity: { domain: "sensor" } } },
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
            consumption_tariff_entity: "Consumption tariff (optional)",
            feed_in_tariff_entity: "Feed-in tariff (optional)",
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
        .map((t) => {
          const st = t.entity && hass?.states?.[t.entity];
          return `${t.entity}:${st?.state ?? ""}:${st?.last_updated ?? ""}`;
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
            color: COLORS.battery,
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
            color: COLORS.grid,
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

      if (cfg.consumption_tariff_entity || cfg.feed_in_tariff_entity) {
        rows.push({
          linked: false,
          left: {
            label: cfg.consumption_tariff_label || "Consumption tariff",
            entity: cfg.consumption_tariff_entity || "",
            color: COLORS.tariffIn,
            fallbackUnit: "",
          },
          right: {
            label: cfg.feed_in_tariff_label || "Feed-in tariff",
            entity: cfg.feed_in_tariff_entity || "",
            color: COLORS.tariffOut,
            fallbackUnit: "",
          },
        });
      }

      return rows;
    }

    _latestUpdatedText(rows) {
      if (!this._hass || !this._hass.states) return "";
      let latest = 0;
      for (const row of rows) {
        for (const tile of [row.left, row.right]) {
          const st = tile.entity && this._hass.states[tile.entity];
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
      const val = getNumericState(this._hass, tile.entity);
      const unit = getUnit(this._hass, tile.entity, tile.fallbackUnit);
      const formatted = formatCompactValue(val, unit);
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
      const ev = findEntity(hass, DEFAULT_ENTITIES.evPower, "_ev_charger_power");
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
      if (!this._hass || this._fetching) return;
      if (!force && Date.now() - this._lastFetch < 55_000) return;

      const series = this._getSeries();
      const entityIds = series.map((s) => s.entity).filter(Boolean);
      if (entityIds.length === 0) return;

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

        const parsed = {};
        for (const eid of entityIds) {
          const raw = res?.[eid] || [];
          const pts = [];
          for (const item of raw) {
            const val = Number(item.s);
            if (!Number.isFinite(val)) continue;
            // HA minimal_response uses epoch seconds in `lu`
            const ts = typeof item.lu === "number" ? item.lu * 1000 : Date.parse(item.lu);
            if (Number.isFinite(ts)) pts.push({ t: ts, v: val });
          }
          // Append live point
          const liveVal = getNumericState(this._hass, eid);
          if (liveVal !== null) {
            pts.push({ t: now.getTime(), v: liveVal });
          }
          parsed[eid] = pts;
        }
        this._history = parsed;
        this._lastFetch = Date.now();
      } catch (_err) {
        // Keep last rendered history on transient WS errors
      } finally {
        this._fetching = false;
        this._render();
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
