import { useState } from "react";
import type { Place, TripRequest } from "../api";
import { PlaceInput } from "./PlaceInput";

const EXAMPLES: { name: string; origin: Place; destination: Place }[] = [
  {
    name: "Chicago → Denver",
    origin: { label: "Chicago, IL", lat: 41.8832, lon: -87.6324 },
    destination: { label: "Denver, CO", lat: 39.7392, lon: -104.9903 },
  },
  {
    name: "Seattle → Boise",
    origin: { label: "Seattle, WA", lat: 47.6062, lon: -122.3321 },
    destination: { label: "Boise, ID", lat: 43.615, lon: -116.2023 },
  },
  {
    name: "Dallas → Atlanta",
    origin: { label: "Dallas, TX", lat: 32.7767, lon: -96.797 },
    destination: { label: "Atlanta, GA", lat: 33.749, lon: -84.388 },
  },
];

const INTERVALS = [10, 25, 50];
const MAX_LOAD = 60_000;
const MAX_DAYS = 14;
const DAY = 86_400_000;

/** Format a date for a datetime-local input, in the browser's time zone. */
function inputValue(date: Date): string {
  return new Date(date.getTime() - date.getTimezoneOffset() * 60_000).toISOString().slice(0, 16);
}

interface Props {
  busy: boolean;
  /** True while waiting to retry after the weather service refused a request. */
  waiting: boolean;
  onSubmit: (trip: TripRequest) => void;
}

export function TripForm({ busy, waiting, onSubmit }: Props) {
  const [origin, setOrigin] = useState<Place | null>(null);
  const [destination, setDestination] = useState<Place | null>(null);
  const [leaveNow, setLeaveNow] = useState(true);
  const [limits] = useState(() => ({
    first: inputValue(new Date()),
    tomorrow: inputValue(new Date(Date.now() + DAY)),
    last: inputValue(new Date(Date.now() + MAX_DAYS * DAY)),
  }));
  const [departure, setDeparture] = useState(limits.tomorrow);
  const [load, setLoad] = useState("42000");
  const [interval, setInterval] = useState(25);
  const [includeRest, setIncludeRest] = useState(true);
  const [submitted, setSubmitted] = useState(false);

  const loadValue = Number(load);
  const errors = {
    origin: origin ? undefined : "Choose a place from the list.",
    destination: destination ? undefined : "Choose a place from the list.",
    load:
      load.trim() && loadValue >= 0 && loadValue <= MAX_LOAD
        ? undefined
        : `Enter a weight from 0 to ${MAX_LOAD.toLocaleString("en-US")} lb.`,
    departure: leaveNow || departure ? undefined : "Choose a date and time.",
  };

  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    setSubmitted(true);
    if (!origin || !destination || errors.load || errors.departure) return;
    onSubmit({
      origin,
      destination,
      departure: leaveNow ? null : departure,
      load_lb: loadValue,
      interval_miles: interval,
      include_rest: includeRest,
    });
  };

  return (
    <form className="trip-form" onSubmit={submit} noValidate>
      <PlaceInput
        label="Origin"
        placeholder="City or address"
        value={origin}
        error={submitted ? errors.origin : undefined}
        onChange={setOrigin}
      />
      <PlaceInput
        label="Destination"
        placeholder="City or address"
        value={destination}
        error={submitted ? errors.destination : undefined}
        onChange={setDestination}
      />
      <p className="examples">
        <span>Examples:</span>
        {EXAMPLES.map((example) => (
          <button
            key={example.name}
            type="button"
            className="link"
            onClick={() => {
              setOrigin(example.origin);
              setDestination(example.destination);
            }}
          >
            {example.name}
          </button>
        ))}
      </p>

      <fieldset className="field">
        <legend>Departure</legend>
        <div className="segmented">
          <label>
            <input type="radio" checked={leaveNow} onChange={() => setLeaveNow(true)} />
            <span>Leave now</span>
          </label>
          <label>
            <input type="radio" checked={!leaveNow} onChange={() => setLeaveNow(false)} />
            <span>Pick a time</span>
          </label>
        </div>
        {!leaveNow && (
          <>
            <input
              type="datetime-local"
              aria-label="Departure date and time"
              aria-describedby="departure-help"
              value={departure}
              min={limits.first}
              max={limits.last}
              onChange={(event) => setDeparture(event.target.value)}
            />
            <p className="hint" id="departure-help">
              Local time at the origin, up to {MAX_DAYS} days ahead.
            </p>
            {submitted && errors.departure && <p className="field-error">{errors.departure}</p>}
          </>
        )}
      </fieldset>

      <div className="row">
        <div className="field">
          <label htmlFor="load">Load weight (lb)</label>
          <input
            id="load"
            type="number"
            inputMode="numeric"
            min={0}
            max={MAX_LOAD}
            step={500}
            value={load}
            aria-invalid={submitted && Boolean(errors.load)}
            aria-describedby={submitted && errors.load ? "load-error" : undefined}
            onChange={(event) => setLoad(event.target.value)}
          />
          {submitted && errors.load && (
            <p className="field-error" id="load-error">
              {errors.load}
            </p>
          )}
        </div>
        <fieldset className="field">
          <legend>Check weather every</legend>
          <div className="segmented">
            {INTERVALS.map((value) => (
              <label key={value}>
                <input
                  type="radio"
                  name="interval"
                  checked={interval === value}
                  onChange={() => setInterval(value)}
                />
                <span>{value} mi</span>
              </label>
            ))}
          </div>
        </fieldset>
      </div>

      <label className="check">
        <input
          type="checkbox"
          checked={includeRest}
          onChange={(event) => setIncludeRest(event.target.checked)}
        />
        <span>
          Include required driver rest
          <small>30 min after 8 h of driving, 10 h after 11 h</small>
        </span>
      </label>

      <button className="primary" type="submit" disabled={busy}>
        {busy ? "Comparing routes…" : "Compare routes"}
      </button>
      {busy && (
        <p className="hint" role="status">
          {waiting
            ? "The free weather service has reached its limit for this minute. Trying again in 20 seconds."
            : "Finding truck routes and checking the forecast along each one. This usually takes 5 to 15 seconds."}
        </p>
      )}
    </form>
  );
}
