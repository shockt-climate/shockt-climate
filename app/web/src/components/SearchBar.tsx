import { useState, type JSX } from "react";
import type { NodeResult, ParseQueryFieldResult, ParseQueryResponse } from "../api/schemas";
import type { LaneMode } from "../types";
import { useParseQuery } from "../hooks/useParseQuery";
import { NodeAutocomplete } from "./NodeAutocomplete";
import { ScenarioSelector } from "./ScenarioSelector";

const ALL_MODES: LaneMode[] = ["vessel", "air", "truck", "rail"];

export interface SearchParams {
  origin: string;
  destination: string;
  cargoT: number | null;
  modes: LaneMode[];
  inlandMode: "truck" | "rail";
  scenario: string;
  compareScenario: string | null;
  hs6: string | null;
  collapse: boolean;
  collapseSensitivity: number | null;
}

interface Props {
  onSubmit: (params: SearchParams) => void;
  loading: boolean;
}

function isLaneMode(s: string): s is LaneMode {
  return s === "vessel" || s === "air" || s === "truck" || s === "rail";
}

function fieldToOriginNode(field: ParseQueryFieldResult): NodeResult {
  const isIso3 = /^[A-Z]{3}$/.test(field.value);
  return {
    node_id: field.value,
    kind: isIso3 ? "country" : field.value.split(":")[0] ?? "port",
    name: field.matched_text,
    iso3: isIso3 ? field.value : "",
    lat: 0,
    lon: 0,
  } as NodeResult;
}

function fieldToDestNode(field: ParseQueryFieldResult): NodeResult {
  const isState = /^[A-Z]{2}$/.test(field.value);
  return {
    node_id: isState ? `destination_state:${field.value}` : field.value,
    kind: isState ? "destination_state" : field.value.split(":")[0] ?? "port",
    name: field.matched_text,
    iso3: isState ? "USA" : "",
    lat: 0,
    lon: 0,
  } as NodeResult;
}

const EXAMPLES = [
  "Singapore to Texas",
  "Bangladesh to Valencia",
  "Taiwan to NY",
];

export function SearchBar({ onSubmit, loading }: Props): JSX.Element {
  const [originNode, setOriginNode] = useState<NodeResult | null>(null);
  const [destinationNode, setDestinationNode] = useState<NodeResult | null>(
    null
  );
  const [cargoT, setCargoT] = useState("");
  const [modes, setModes] = useState<Set<LaneMode>>(new Set(ALL_MODES));
  const [inlandMode, setInlandMode] = useState<"truck" | "rail">("truck");
  const [scenario, setScenario] = useState("open");
  const [compareScenario, setCompareScenario] = useState<string | null>(null);
  const [hs6, setHs6] = useState("");
  const [collapse, setCollapse] = useState(true);
  const [collapseSensitivity, setCollapseSensitivity] = useState<number | null>(
    null
  );
  const [queryText, setQueryText] = useState("");
  const [advancedOpen, setAdvancedOpen] = useState(false);

  const {
    parse,
    loading: parseLoading,
    error: parseError,
  } = useParseQuery();

  function handleScenarioChange(next: string) {
    setScenario(next);
    if (compareScenario === next) setCompareScenario(null);
  }

  function toggleMode(mode: LaneMode) {
    setModes((prev) => {
      const next = new Set(prev);
      if (next.has(mode)) next.delete(mode);
      else next.add(mode);
      return next;
    });
  }

  function applyParseResult(result: ParseQueryResponse) {
    if (result.origin) setOriginNode(fieldToOriginNode(result.origin));
    if (result.destination)
      setDestinationNode(fieldToDestNode(result.destination));
    if (result.scenario) handleScenarioChange(result.scenario.value);
    if (result.cargo_t != null) setCargoT(String(result.cargo_t));
    if (result.modes) {
      const parsed = result.modes.filter(isLaneMode);
      if (parsed.length > 0) setModes(new Set(parsed));
    }
    if (result.inland_mode) {
      const v = result.inland_mode.value;
      if (v === "truck" || v === "rail") setInlandMode(v);
    }
    if (result.hs6) setHs6(result.hs6.value);
  }

  function submitFromFields() {
    if (!originNode || !destinationNode) return;

    const origin = originNode.iso3 || originNode.node_id;
    const destination =
      destinationNode.kind === "destination_state"
        ? destinationNode.node_id.replace("destination_state:", "")
        : destinationNode.node_id;

    onSubmit({
      origin,
      destination,
      cargoT: cargoT ? Number(cargoT) : null,
      modes: [...modes],
      inlandMode,
      scenario,
      compareScenario,
      hs6: hs6 || null,
      collapse,
      collapseSensitivity: collapse ? collapseSensitivity : null,
    });
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();

    if (queryText.trim()) {
      const result = await parse(queryText);
      if (result) {
        applyParseResult(result);

        if (result.complete && result.origin && result.destination) {
          const parsedModes = result.modes?.filter(isLaneMode);
          const ilm = result.inland_mode?.value;

          onSubmit({
            origin: result.origin.value,
            destination: result.destination.value,
            cargoT: result.cargo_t,
            modes:
              parsedModes && parsedModes.length > 0 ? parsedModes : [...modes],
            inlandMode:
              ilm === "truck" || ilm === "rail" ? ilm : inlandMode,
            scenario: result.scenario?.value ?? scenario,
            compareScenario,
            hs6: result.hs6?.value ?? (hs6 || null),
            collapse,
            collapseSensitivity: collapse ? collapseSensitivity : null,
          });
          return;
        }
      }
    }

    submitFromFields();
  }

  const canSubmit =
    !!queryText.trim() || (!!originNode && !!destinationNode);

  return (
    <form className="search-form" onSubmit={handleSubmit}>
      {/* Panel 1: Free-form query */}
      <div className="search-panel">
        <label className="panel-label">Describe your route</label>
        <div className="query-input">
          <input
            type="text"
            value={queryText}
            onChange={(e) => setQueryText(e.target.value)}
            placeholder='e.g. "Taiwan to Texas, 500 tonnes, red sea closed"'
            disabled={parseLoading}
          />
          {parseLoading && (
            <span className="query-input-status">Parsing...</span>
          )}
          {parseError && (
            <span className="query-input-error">{parseError}</span>
          )}
        </div>
        <div className="example-chips">
          <span className="example-chips-label">Try:</span>
          {EXAMPLES.map((ex) => (
            <button
              key={ex}
              type="button"
              className="example-chip"
              onClick={() => {
                setQueryText(ex);
              }}
            >
              {ex}
            </button>
          ))}
        </div>
      </div>

      {/* Panel 2: Structured inputs */}
      <div className="search-panel">
        <label className="panel-label">Or set route parameters</label>

        <div className="search-bar-inputs">
          <NodeAutocomplete
            label="Origin"
            value={originNode}
            onChange={setOriginNode}
            placeholder="Country or port..."
          />
          <NodeAutocomplete
            label="Destination"
            kind="destination_state,eu_seaport"
            value={destinationNode}
            onChange={setDestinationNode}
            placeholder="US state or EU port..."
          />
          <label>
            Cargo (tonnes)
            <input
              type="number"
              min="0"
              step="0.1"
              value={cargoT}
              onChange={(e) => setCargoT(e.target.value)}
              placeholder="Optional"
            />
          </label>
        </div>

        <div className="search-bar-options">
          <fieldset className="mode-checkboxes">
            <legend>Modes</legend>
            {ALL_MODES.map((mode) => (
              <label key={mode}>
                <input
                  type="checkbox"
                  checked={modes.has(mode)}
                  onChange={() => toggleMode(mode)}
                />
                {mode}
              </label>
            ))}
          </fieldset>
        </div>

        <div className="advanced-toggle-wrapper">
          <button
            type="button"
            className="options-toggle"
            onClick={() => setAdvancedOpen((v) => !v)}
            aria-expanded={advancedOpen}
          >
            {advancedOpen ? "▾ Advanced options" : "▸ Advanced options"}
          </button>
        </div>

        {advancedOpen && (
          <div className="options-body">
            <ScenarioSelector
              scenario={scenario}
              compareScenario={compareScenario}
              onScenarioChange={handleScenarioChange}
              onCompareChange={setCompareScenario}
            />

            <label>
              Inland mode
              <select
                value={inlandMode}
                onChange={(e) => {
                  const v = e.target.value;
                  if (v === "truck" || v === "rail") setInlandMode(v);
                }}
              >
                <option value="truck">Truck</option>
                <option value="rail">Rail</option>
              </select>
            </label>

            <label>
              HS-6 code
              <input
                type="text"
                value={hs6}
                onChange={(e) => setHs6(e.target.value)}
                placeholder="e.g. 841810"
                maxLength={6}
              />
            </label>
          </div>
        )}
      </div>

      {/* Calculate — applies to text or structured inputs */}
      <button
        type="submit"
        className="calculate-button"
        disabled={loading || parseLoading || !canSubmit}
      >
        {loading || parseLoading ? "Calculating..." : "Calculate"}
      </button>

      {/* Panel 3: Grouping controls */}
      <div className="search-panel">
        <label className="panel-label">Display</label>

        <label className="collapse-toggle">
          <input
            type="checkbox"
            checked={collapse}
            onChange={(e) => setCollapse(e.target.checked)}
          />
          Group similar routes
        </label>

        {collapse && (
          <label className="granularity-slider">
            Grouping granularity
            <div className="slider-row">
              <span className="slider-label">Fewer</span>
              <input
                type="range"
                min={1.5}
                max={6}
                step={0.5}
                value={7.5 - (collapseSensitivity ?? 3)}
                onChange={(e) =>
                  setCollapseSensitivity(7.5 - Number(e.target.value))
                }
              />
              <span className="slider-label">More</span>
            </div>
          </label>
        )}
      </div>
    </form>
  );
}
