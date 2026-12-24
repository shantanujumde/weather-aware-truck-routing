import { useQuery } from "@tanstack/react-query";
import { useEffect, useId, useState } from "react";
import { searchPlaces, type Place } from "../api";

interface Props {
  label: string;
  placeholder: string;
  value: Place | null;
  error?: string;
  onChange: (place: Place | null) => void;
}

/** A search box with a keyboard-friendly list of matching places. */
export function PlaceInput({ label, placeholder, value, error, onChange }: Props) {
  const id = useId();
  const [text, setText] = useState("");
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);

  useEffect(() => {
    const timer = setTimeout(() => setQuery(text.trim()), 300);
    return () => clearTimeout(timer);
  }, [text]);

  const search = useQuery({
    queryKey: ["places", query],
    queryFn: ({ signal }) => searchPlaces(query, signal),
    enabled: open && query.length >= 3,
    staleTime: Infinity,
  });
  const places = search.data ?? [];
  const showList = open && !value && query.length >= 3 && query === text.trim();

  const choose = (place: Place) => {
    onChange(place);
    setText("");
    setOpen(false);
  };

  const handleKey = (event: React.KeyboardEvent) => {
    if (event.key === "Escape") setOpen(false);
    if (!showList || !places.length) return;
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      const step = event.key === "ArrowDown" ? 1 : places.length - 1;
      setActive((active + step) % places.length);
    } else if (event.key === "Enter") {
      event.preventDefault();
      choose(places[active]);
    }
  };

  return (
    <div className="field place">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        role="combobox"
        aria-expanded={showList}
        aria-controls={`${id}-list`}
        aria-autocomplete="list"
        aria-activedescendant={showList && places.length ? `${id}-${active}` : undefined}
        aria-invalid={Boolean(error)}
        aria-describedby={error ? `${id}-error` : undefined}
        autoComplete="off"
        placeholder={placeholder}
        value={value?.label ?? text}
        onChange={(event) => {
          if (value) onChange(null);
          setText(event.target.value);
          setActive(0);
          setOpen(true);
        }}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        onKeyDown={handleKey}
      />
      {error && (
        <p className="field-error" id={`${id}-error`}>
          {error}
        </p>
      )}
      {showList && (
        <ul className="suggestions" role="listbox" id={`${id}-list`} aria-label={label}>
          {places.map((place, index) => (
            <li
              key={`${place.label}-${place.lat}-${place.lon}`}
              id={`${id}-${index}`}
              role="option"
              aria-selected={index === active}
              // Runs before the input loses focus and closes the list.
              onMouseDown={(event) => {
                event.preventDefault();
                choose(place);
              }}
              onMouseEnter={() => setActive(index)}
            >
              {place.label}
            </li>
          ))}
          {!places.length && (
            <li className="hint" role="presentation">
              {search.isFetching
                ? "Searching…"
                : search.isError
                  ? search.error.message
                  : "No US places match. Check the spelling."}
            </li>
          )}
        </ul>
      )}
    </div>
  );
}
