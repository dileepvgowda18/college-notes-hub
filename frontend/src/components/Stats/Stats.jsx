import "./Stats.css";
import { useEffect, useState } from "react";

const stats = [
  { key: "notes", title: "Notes" },
  { key: "students", title: "Students" },
  { key: "subjects", title: "Subjects" },
  { key: "colleges", title: "Colleges" },
];

function Stats() {
  const [values, setValues] = useState(null);
  const [hasError, setHasError] = useState(false);

  useEffect(() => {
    const controller = new AbortController();

    fetch(`${import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:5000"}/api/stats`, {
      signal: controller.signal,
    })
      .then((response) => {
        if (!response.ok) throw new Error("Statistics request failed");
        return response.json();
      })
      .then((data) => {
        setValues({
          notes: Number.isFinite(data.notes) ? data.notes : 0,
          students: Number.isFinite(data.students) ? data.students : 0,
          subjects: Number.isFinite(data.subjects) ? data.subjects : 0,
          colleges: Number.isFinite(data.colleges) ? data.colleges : 0,
        });
      })
      .catch((error) => {
        if (error.name !== "AbortError") setHasError(true);
      });

    return () => controller.abort();
  }, []);

  return (
    <section className="stats">
      <h2>Our Impact</h2>

      <div className="stats-grid">
        {stats.map((item) => (
          <StatCard key={item.key} item={item} value={values?.[item.key]} hasError={hasError} />
        ))}
      </div>
    </section>
  );
}

function StatCard({ item, value, hasError }) {
  const [displayValue, setDisplayValue] = useState(0);

  useEffect(() => {
    if (value === undefined) return undefined;
    const duration = 650;
    const startTime = performance.now();
    let frameId;

    const animate = (currentTime) => {
      const progress = Math.min((currentTime - startTime) / duration, 1);
      const easedProgress = 1 - (1 - progress) ** 3;
      setDisplayValue(Math.round(value * easedProgress));
      if (progress < 1) frameId = requestAnimationFrame(animate);
    };

    frameId = requestAnimationFrame(animate);
    return () => cancelAnimationFrame(frameId);
  }, [value]);

  return (
    <div className="stat-card">
      {value === undefined && !hasError ? (
        <div className="stat-skeleton" aria-label="Loading statistic" />
      ) : (
        <h3>{hasError ? "--" : displayValue.toLocaleString()}</h3>
      )}
            <p>{item.title}</p>
    </div>
  );
}

export default Stats;