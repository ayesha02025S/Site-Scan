/**
 * AsjustmentsSettings.tsx
 * 
 * Displays The Adjustment Tab
 */
"use client";

import { useThemePreferences } from "./ThemeProvider";

/**
 * User can choose whether they want all text colors to be:
 *        - All Black
 *        - All White
 *        - Off Colored White
 *        - Follow The Theme Selected: DEFAULT
 */
const textOptions = [
  {
    id: "off",
    name: "No Adjustment",
    description: "Use the selected theme's normal text colors.",
  },
  {
    id: "white",
    name: "White",
    description: "Make all text white.",
  },
  {
    id: "off-white",
    name: "Off-white",
    description: "Use a soft cream-white text color.",
  },
  {
    id: "black",
    name: "Black",
    description: "Make all text black.",
  },
] as const;

/**
 * User can change most of their text to a different size.
 * 
 * Small, Default, Large, or Extra Large.
 */
const fontSizeOptions = [
  { id: "small", name: "Small", description: "Smaller text throughout the website." },
  { id: "default", name: "Default", description: "Use the standard text size." },
  { id: "large", name: "Large", description: "Larger text throughout the website." },
  { id: "extra-large", name: "Extra Large", description: "Significantly larger text." },
] as const;

/**
 * User can adjust their font style.
 * 
 * System (default), Arial, Verdana, or Georgia.
 */
const fontStyleOptions = [
  { id: "system", name: "System Default", description: "Use the device's default font." },
  { id: "arial", name: "Arial", description: "A clean, familiar sans-serif font." },
  { id: "verdana", name: "Verdana", description: "A spacious, readable sans-serif font." },
  { id: "georgia", name: "Georgia", description: "A traditional serif font." },
] as const;

export default function AdjustmentsSettings() {
  const {
    preferences,
    ready,
    saving,
    error,
    updatePreferences,
  } = useThemePreferences();

  if (!ready) {
    return <p className="settings-loading">Loading adjustments...</p>;
  }

  return (
    <section className="settings-page">
      <div className="settings-title">
        <h2>Adjustments</h2>
        <p>Customize how information is displayed.</p>
      </div>

      <div className="settings-group">
        <label htmlFor="text-color">Adjust Text Color</label>
        <p className="settings-description">
          Choose a text color for your workspace.
        </p>

        <div className="text-color-options">
          {textOptions.map((option) => (
            <button
              key={option.id}
              type="button"
              className={`text-color-option ${
                preferences.textColor === option.id ? "selected" : ""
              }`}
              onClick={() =>
                void updatePreferences({
                  textColor: option.id,
                })
              }
              disabled={saving}
              aria-pressed={preferences.textColor === option.id}
            >
              <span className={`text-color-preview ${option.id}`} />
              <span className="text-color-content">
                <strong>{option.name}</strong>
                <small>{option.description}</small>
              </span>
              {preferences.textColor === option.id && (
                <span className="text-color-check" aria-hidden="true">
                  ✓
                </span>
              )}
            </button>
          ))}
        </div>
      </div>

      <div className="settings-group">
        <h3 id="font-size-heading">Font Size</h3>
        <p className="settings-description">
          Adjust the size of text throughout your workspace.
        </p>

        <div className="text-color-options" role="group" aria-labelledby="font-size-heading">
          {fontSizeOptions.map((option) => (
            <button
              key={option.id}
              type="button"
              className={`text-color-option ${
                preferences.fontSize === option.id ? "selected" : ""
              }`}
              onClick={() =>
                void updatePreferences({
                  fontSize: option.id,
                })
              }
              disabled={saving}
              aria-pressed={preferences.fontSize === option.id}
            >
              <span className="text-color-content">
                <strong>{option.name}</strong>
                <small>{option.description}</small>
              </span>

              {preferences.fontSize === option.id && (
                <span className="text-color-check" aria-hidden="true">
                  ✓
                </span>
              )}
            </button>
          ))}
        </div>
      </div>

      <div className="settings-group">
        <h3 id="font-style-heading">Font Style</h3>
        <p className="settings-description">
          Choose the typeface used throughout your workspace.
        </p>

        <div className="text-color-options" role="group" aria-labelledby="font-style-heading">
          {fontStyleOptions.map((option) => (
            <button
              key={option.id}
              type="button"
              className={`text-color-option ${
                preferences.fontStyle === option.id ? "selected" : ""
              }`}
              onClick={() =>
                void updatePreferences({
                  fontStyle: option.id,
                })
              }
              disabled={saving}
              aria-pressed={preferences.fontStyle === option.id}
            >
              <span className="text-color-content">
                <strong>{option.name}</strong>
                <small>{option.description}</small>
              </span>

              {preferences.fontStyle === option.id && (
                <span className="text-color-check" aria-hidden="true">
                  ✓
                </span>
              )}
            </button>
          ))}
        </div>
      </div>

      {saving && (
        <p className="settings-status" role="status">
          Saving adjustments...
        </p>
      )}

      {error && (
        <p className="settings-error" role="alert">
          {error}
        </p>
      )}
    </section>
  );
}
