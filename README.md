# Eco-Loop AI: System Architecture & Technical Report

## 1. Executive Summary
**Eco-Loop AI** is an autonomous building energy management system that combines Large Language Models (LLMs) with building physics simulation. Running a 100% local open-source LLM (**Qwen 2.5 3B via Ollama**) connected to the U.S. Department of Energy's **EnergyPlus Simulator** via Python C-API (`pyenergyplus`), Eco-Loop dynamically controls HVAC setpoints, fan flow rates, and outdoor air ventilation. The system balances occupant thermal comfort (Fanger PMV index $[-0.5, +0.5]$), grid power demand ($\text{kW}$), electricity consumption ($\text{kWh}$), and carbon footprint ($\text{kg CO}_2$).

---

video link : "https://drive.google.com/file/d/1rw_0d6_-Ze669A6DFTO27UHWtbKlSyKg/view?usp=drive_link"

## 2. Tool-Calling Architecture (Multi-Turn ReAct Loop)

Eco-Loop uses a multi-turn **ReAct (Reason + Act)** agent framework. At every hourly simulation boundary, the LLM autonomously investigates building physics using tools before executing control actions.

```mermaid
graph TD
    A[1. EnergyPlus Simulator Runs Physics] -->|Hourly Signal via pyenergyplus| B[2. Python Orchestrator Pauses EnergyPlus]
    B -->|Start ReAct Loop| C[3. Local AI Brain: Ollama Qwen 2.5 3B]
    C -->|Turn 1: Read Live Telemetry| D[4. Sensor Tools: get_zone_state, get_weather_forecast, get_energy_summary]
    D -->|Return Room Temps, PMV & Energy JSON| C
    C -->|Turn 2: Send Control Actions| E[5. Actuator Tools: set_zone_setpoint, set_outdoor_air_flow, set_fan_flow_rate]
    E -->|Validation & Memory Injection| A
    B -->|Log Telemetry & Decisions| F[6. SQLite Database & Live Streamlit Dashboard]
```

### Key Tool Registry Components:
1. **Telemetry Read Tools**:
   * `get_zone_state(zone_name="ALL")`: Returns indoor temperatures, active setpoints, and PMV comfort indices for all 5 zones (`SPACE1-1` to `SPACE5-1`).
   * `get_weather_forecast()`: Retrieves outdoor weather temperature ($^\circ\text{C}$).
   * `get_energy_summary()`: Retrieves electricity usage ($\text{kWh}$), instantaneous power demand ($\text{kW}$), and carbon emissions ($\text{kg CO}_2$).
2. **Actuator Control Tools**:
   * `set_zone_setpoint(zone_name, cooling_setpoint, heating_setpoint)`: Sets thermostat cooling ($20\text{--}28^\circ\text{C}$) and heating ($16\text{--}22^\circ\text{C}$) setpoints.
   * `set_outdoor_air_flow(flow_rate_m3_s)`: Controls outdoor air economizer dampers for free cooling.
   * `set_fan_flow_rate(flow_rate_kg_s)`: Adjusts supply fan airflow to reduce fan motor electricity consumption.
3. **In-Memory C-API Pointer Override**:
   * Decisions are written directly to EnergyPlus memory pointers in sub-milliseconds without stopping the simulation or editing files on disk.

---

## 3. Prompt Engineering Strategies

1. **Active Investigation (No Telemetry Spoon-Feeding)**:
   * The initial user prompt contains no static telemetry snapshots. It simply notifies the LLM that a new hour has started and instructs it to autonomously call sensor tools to discover building health.
2. **Embedded Thermodynamic Guardrails**:
   * Prompts enforce strict HVAC constraints: PMV target range $[-0.5, +0.5]$, mandatory deadband $\ge 0.5^\circ\text{C}$ (`Cooling - Heating >= 0.5°C`), and strict numerical temperature bounds.
3. **Concise Reasoning Enforcement**:
   * Prompts restrict explanations to strictly 1–2 short sentences, eliminating multi-paragraph reasoning loops and preventing plain-text code hallucinations.

---

## 4. Prompt Latency & Inference Management

1. **100% Local Edge Inference**:
   * Running Ollama locally eliminates cloud network latency, external security risks, and recurring API subscription costs.
2. **Hard-Capped Execution (`max_turns=3`)**:
   * The ReAct agent loop is capped at a maximum of 3 turns per hour.
3. **Early Exit Optimization**:
   * As soon as an actuator tool (`set_zone_setpoint`, etc.) is executed on Turn 2, the ReAct loop breaks immediately, conserving CPU/GPU cycles.
4. **Real-World Control Window Alignment**:
   * On consumer CPU hardware, multi-turn LLM inference takes ~20–40 seconds per decision hour. In commercial buildings where HVAC setpoints evaluate once every 3,600 seconds (1 hour), a 30-second decision window consumes $<1\%$ of the available time budget (and drops to $<2$ seconds on GPU hardware).
5. **Fail-Safe Fallback**:
   * If an error occurs or no actuator tool is called, the orchestrator automatically holds previous stable setpoints, ensuring zero building operational disruption.

---

## 5. Technical Approach to Handling Lengthy Simulation Logs

EnergyPlus simulations generate millions of lines of unstructured diagnostic log text (`.err`, `.eso`, `.stat`). Eco-Loop handles this via an event-driven data pipeline:

1. **Event-Driven Visual Console**:
   * Suppresses per-timestep terminal spam. Terminal output logs structured 4-part visual blocks only at exact hourly decision boundaries:
     * `[SIMULATOR OUTPUT VALUES]`: Live weather, room temperatures, and power demand.
     * `[AI MONITORING & DATA CONSUMPTION]`: Transparent record of tools invoked during Turn 1.
     * `[LLM DECISION & REASONING]`: Sanitized 1–2 sentence engineering justification.
     * `[ACTUATOR FORWARD INJECTION]`: Real-time C-API memory injection confirmation.
2. **Output Sanitization & Truncation**:
   * Raw LLM responses are intercepted, stripped of markdown headers, and truncated to $\le 250$ characters before printing.
3. **Structured SQLite Persistence (`runs.db`)**:
   * All variables, PMV indices, power rates, and AI tool calls stream directly into a relational SQLite database at runtime.
4. **Automated ETL & Streamlit Dashboard**:
   * An aggregation script (`build_dashboard_data.py`) processes `runs.db` and exports `dashboard_data.json`. An interactive **Streamlit Dashboard (`dashboard.py`)** renders side-by-side comparative time-series graphs, comfort distributions, and carbon footprint reduction cards.
