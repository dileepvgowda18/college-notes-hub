import "./Categories.css";

const categories = [
  {
    icon: "💻",
    title: "Computer Science",
    notes: "250+ Notes",
  },
  {
    icon: "🖥️",
    title: "Information Science",
    notes: "180+ Notes",
  },
  {
    icon: "⚡",
    title: "Electronics",
    notes: "150+ Notes",
  },
  {
    icon: "⚙️",
    title: "Mechanical",
    notes: "170+ Notes",
  },
  {
    icon: "🏗️",
    title: "Civil",
    notes: "120+ Notes",
  },
  {
    icon: "📈",
    title: "MBA",
    notes: "90+ Notes",
  },
  {
    icon: "💼",
    title: "BCom",
    notes: "80+ Notes",
  },
  {
    icon: "🧑‍💻",
    title: "BCA",
    notes: "140+ Notes",
  },
];

function Categories() {
  return (
    <section className="categories">
      <h2>Browse by Department</h2>

      <div className="category-grid">
        {categories.map((category, index) => (
          <div className="category-card" key={index}>
            <div className="category-icon">{category.icon}</div>

            <h3>{category.title}</h3>

            <p>{category.notes}</p>

            <button>View Notes</button>
          </div>
        ))}
      </div>
    </section>
  );
}

export default Categories;