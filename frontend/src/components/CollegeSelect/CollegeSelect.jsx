import { useEffect, useState } from "react";
import "./CollegeSelect.css";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, "");

function CollegeSelect({ id = "college", value, onChange, customValue, onCustomChange }) {
  const [colleges, setColleges] = useState([]);
  const [search, setSearch] = useState(value === "Other" ? "" : value || "");
  const [isOpen, setIsOpen] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [apiError, setApiError] = useState(false);

  const fetchColleges = async (query = "") => {
    try {
      if (!API_BASE_URL) throw new Error("Missing VITE_API_BASE_URL");
      setApiError(false);
      const response = await fetch(`${API_BASE_URL}/api/colleges${query ? `?search=${encodeURIComponent(query)}` : ""}`);
      if (!response.ok) throw new Error("Unable to load colleges");
      setColleges(await response.json());
    } catch {
      setApiError(true);
      setColleges([]);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchColleges();
  }, []);

  useEffect(() => {
    setSearch(value === "Other" ? "" : value || "");
  }, [value]);

  const handleSearchChange = (event) => {
    const nextSearch = event.target.value;
    setSearch(nextSearch);
    if (value !== "") onChange("");
    setIsOpen(true);
    fetchColleges(nextSearch.trim());
  };

  const selectCollege = (collegeName) => {
    setSearch(collegeName);
    onChange(collegeName);
    setIsOpen(false);
  };

  const selectOther = () => {
    setSearch("");
    onChange("Other");
    setIsOpen(false);
  };

  return (
    <div className="college-select">
      <label htmlFor={`${id}-search`}>College Name</label>
      <div className="college-select__control">
        <input
          id={`${id}-search`}
          type="text"
          placeholder="Search college..."
          value={value === "Other" ? "Other" : search}
          onChange={handleSearchChange}
          onFocus={() => setIsOpen(true)}
          autoComplete="off"
          required={value !== "Other"}
          aria-expanded={isOpen}
          aria-controls={`${id}-options`}
        />
        {isOpen && value !== "Other" && (
          <div className="college-select__options" id={`${id}-options`} role="listbox">
            {isLoading && <div className="college-select__message">Loading colleges...</div>}
            {!isLoading && apiError && <div className="college-select__message college-select__message--error">Unable to load colleges. Please try again.</div>}
            {!isLoading && !apiError && colleges.length === 0 && <div className="college-select__message">No colleges found.</div>}
            {!isLoading && !apiError && colleges.map((college) => (
              <button
                type="button"
                role="option"
                className="college-select__option"
                key={college.id}
                onMouseDown={(event) => event.preventDefault()}
                onClick={() => selectCollege(college.name)}
              >
                <span>{college.name}</span>
                {college.district && <small>{college.district}</small>}
              </button>
            ))}
            <button
              type="button"
              role="option"
              className="college-select__option college-select__option--other"
              onMouseDown={(event) => event.preventDefault()}
              onClick={selectOther}
            >
              Other
            </button>
          </div>
        )}
      </div>
      {value === "Other" && (
        <div className="college-select__custom">
          <label htmlFor={`${id}-custom`}>Enter College Name</label>
          <input
            id={`${id}-custom`}
            type="text"
            placeholder="Enter your college name"
            value={customValue}
            onChange={onCustomChange}
            required
          />
        </div>
      )}
    </div>
  );
}

export default CollegeSelect;
