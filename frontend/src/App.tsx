import { FormEvent, useEffect, useMemo, useState } from "react";
import {
  BarChart3,
  Boxes,
  CalendarDays,
  ChevronRight,
  CircleDollarSign,
  ClipboardList,
  Download,
  Edit3,
  Flower2,
  LayoutDashboard,
  Menu,
  PackageCheck,
  Plus,
  ReceiptIndianRupee,
  Settings,
  ShoppingBag,
  Search,
  TrendingUp,
  Trash2,
  Warehouse,
  X,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api, download, getAssetUrl, getToken, login, logout } from "./api";
import type { CalendarEvent, DashboardSummary, Material, Order, Product, ProductionTask, Purchase } from "./types";

const navItems = [
  ["Dashboard", LayoutDashboard],
  ["Products", Flower2],
  ["Production", ClipboardList],
  ["Inventory", Warehouse],
  ["Purchases", ShoppingBag],
  ["Investment & Expenses", CircleDollarSign],
  ["Cost Calculator", TrendingUp],
  ["Orders", PackageCheck],
  ["Sales", ReceiptIndianRupee],
  ["Calendar & Deadlines", CalendarDays],
  ["Analytics & Reports", BarChart3],
  ["Settings", Settings],
] as const;

type Section = (typeof navItems)[number][0];

function formatMoney(value: number): string {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(value);
}

function calculatePurchaseTotal(quantity: number, unitPrice: number): number {
  const safeQuantity = Number.isFinite(quantity) ? Math.max(0, quantity) : 0;
  const safeUnitPrice = Number.isFinite(unitPrice) ? Math.max(0, unitPrice) : 0;
  return safeQuantity * safeUnitPrice;
}

function LoginPage({ onLogin }: { onLogin: () => void }) {
  const [email, setEmail] = useState("bhoomika@brundu7");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await login(email, password);
      onLogin();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="grid min-h-screen place-items-center bg-gradient-to-br from-cream via-white to-pink/20 p-6">
      <section className="card w-full max-w-md p-8">
        <div className="mb-8 flex items-center gap-3">
          <div className="grid h-12 w-12 place-items-center rounded-2xl bg-pink/50"><Flower2 /></div>
          <div><h1 className="text-2xl font-semibold">BloomCraft Manager</h1><p className="text-sm text-brown/60">Private business workspace</p></div>
        </div>
        <form onSubmit={submit} className="space-y-4">
          <label className="block text-sm font-medium">Email<input className="field mt-2" type="email" value={email} onChange={(e) => setEmail(e.target.value)} /></label>
          <label className="block text-sm font-medium">Password<input className="field mt-2" type="password" value={password} onChange={(e) => setPassword(e.target.value)} required /></label>
          {error && <p className="rounded-2xl bg-red-50 p-3 text-sm text-red-700">{error}</p>}
          <button className="btn-primary w-full" disabled={busy}>{busy ? "Signing in..." : "Sign in"}</button>
        </form>
        <p className="mt-6 text-center text-xs text-brown/50">Local-first · Secure owner access · SQLite database</p>
      </section>
    </main>
  );
}

function PageHeader({ title, subtitle, action }: { title: string; subtitle: string; action?: React.ReactNode }) {
  return <div className="mb-7 flex flex-wrap items-end justify-between gap-4"><div><h1 className="text-3xl font-semibold">{title}</h1><p className="mt-1 text-sm text-brown/60">{subtitle}</p></div>{action}</div>;
}

function Notice({ notice }: { notice: { kind: "success" | "error"; text: string } | null }) {
  if (!notice) return null;
  return (
    <p className={`mb-5 rounded-2xl p-4 text-sm ${notice.kind === "success" ? "bg-sage/20" : "bg-red-50 text-red-700"}`}>
      {notice.text}
    </p>
  );
}

function statusStyle(status: string): string {
  if (status === "Completed" || status === "Available for Sale") return "bg-sage/25";
  if (status === "Discontinued" || status === "Cancelled") return "bg-red-100 text-red-700";
  if (status === "In Progress" || status === "In progress") return "bg-blue-100 text-blue-700";
  if (status === "Waiting for Materials") return "bg-amber-100 text-amber-800";
  if (status === "Delayed") return "bg-orange-100 text-orange-800";
  return "bg-pink/25";
}

function StatCard({ label, value, detail, icon: Icon }: { label: string; value: string; detail: string; icon: typeof TrendingUp }) {
  return <article className="card p-5"><div className="flex items-start justify-between"><div><p className="text-xs font-semibold uppercase tracking-wider text-brown/50">{label}</p><p className="mt-2 text-2xl font-semibold">{value}</p><p className="mt-1 text-xs text-brown/50">{detail}</p></div><div className="grid h-10 w-10 place-items-center rounded-2xl bg-pink/30"><Icon size={19} /></div></div></article>;
}

function DashboardPage() {
  const [data, setData] = useState<DashboardSummary | null>(null);
  const [monthly, setMonthly] = useState<Array<{ month: string; revenue: number; expenses: number; profit: number }>>([]);
  const [error, setError] = useState("");
  useEffect(() => {
    Promise.all([api<DashboardSummary>("/api/v1/dashboard/summary"), api<typeof monthly>("/api/v1/dashboard/monthly")])
      .then(([summary, chart]) => { setData(summary); setMonthly(chart); })
      .catch((err: Error) => setError(err.message));
  }, []);
  if (error) return <p className="rounded-2xl bg-red-50 p-4 text-red-700">{error}</p>;
  if (!data) return <p className="text-brown/60">Loading dashboard...</p>;
  const f = data.financial;
  return <>
    <PageHeader title="Good morning" subtitle="Your business at a glance" />
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <StatCard label="Total investment" value={formatMoney(f.total_investment)} detail="Owner capital" icon={CircleDollarSign} />
      <StatCard label="Total revenue" value={formatMoney(f.total_revenue)} detail="Recognized on delivery" icon={TrendingUp} />
      <StatCard label="Available cash" value={formatMoney(f.available_cash)} detail="Investment + receipts - expenses" icon={ReceiptIndianRupee} />
      <StatCard label="Outstanding" value={formatMoney(f.outstanding_customer_payments)} detail="Customer receivable" icon={ShoppingBag} />
    </div>
    <div className="mt-5 grid gap-5 xl:grid-cols-3">
      <section className="card p-6 xl:col-span-2">
        <h2 className="mb-5 text-lg font-semibold">Monthly performance</h2>
        <div className="h-72"><ResponsiveContainer><AreaChart data={monthly}><defs><linearGradient id="rev" x1="0" y1="0" x2="0" y2="1"><stop offset="5%" stopColor="#E9B8C1" stopOpacity={0.7}/><stop offset="95%" stopColor="#E9B8C1" stopOpacity={0}/></linearGradient></defs><CartesianGrid strokeDasharray="3 3" vertical={false}/><XAxis dataKey="month"/><YAxis/><Tooltip/><Area dataKey="revenue" stroke="#9CAA91" fill="url(#rev)" /></AreaChart></ResponsiveContainer></div>
      </section>
      <section className="card p-6"><h2 className="text-lg font-semibold">Production overview</h2><div className="mt-5 space-y-4">{[["Completed", data.production.completed_products], ["In progress", data.production.in_progress], ["Pending", data.production.pending], ["Overdue", data.production.overdue]].map(([label, value]) => <div key={label as string} className="flex items-center justify-between rounded-2xl bg-cream/70 p-4"><span className="text-sm">{label}</span><strong>{value}</strong></div>)}</div></section>
    </div>
    <div className="mt-5 grid gap-5 lg:grid-cols-2">
      <section className="card p-6"><h2 className="text-lg font-semibold">Upcoming deadlines</h2><div className="mt-4 space-y-3">{data.production.upcoming_deadlines.length ? data.production.upcoming_deadlines.map((item) => <div key={item.id} className="flex items-center justify-between rounded-2xl bg-cream/60 p-4"><div><p className="font-medium">{item.title}</p><p className="text-xs text-brown/50">{item.deadline}</p></div><ChevronRight size={18}/></div>) : <p className="text-sm text-brown/50">No upcoming deadlines</p>}</div></section>
      <section className="card p-6"><h2 className="text-lg font-semibold">Inventory alerts</h2><div className="mt-4 space-y-3">{data.inventory.low_stock.length ? data.inventory.low_stock.map((item) => <div key={item.id} className="flex items-center justify-between rounded-2xl bg-pink/15 p-4"><span>{item.name}</span><span className="text-sm font-semibold">{item.available} / {item.minimum}</span></div>) : <p className="text-sm text-brown/50">No low-stock materials</p>}</div></section>
    </div>
  </>;
}

function ProductsPage() {
  const [rows, setRows] = useState<Product[]>([]);
  const [show, setShow] = useState(false);
  const [editing, setEditing] = useState<Product | null>(null);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("All");
  const [sort, setSort] = useState("name");
  const [notice, setNotice] = useState<{ kind: "success" | "error"; text: string } | null>(null);
  const load = () => api<Product[]>("/api/v1/products").then(setRows);
  useEffect(() => { load().catch(console.error); }, []);

  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase();
    return rows
      .filter((row) => !query || row.name.toLowerCase().includes(query) || row.product_code.toLowerCase().includes(query))
      .filter((row) => statusFilter === "All" || row.status === statusFilter)
      .sort((a, b) => {
        if (sort === "price") return b.selling_price - a.selling_price;
        if (sort === "status") return a.status.localeCompare(b.status);
        return a.name.localeCompare(b.name);
      });
  }, [rows, search, statusFilter, sort]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const data = Object.fromEntries(form.entries());
    const payload = {
      ...data,
      selling_price: Number(data.selling_price),
      material_cost: Number(data.material_cost),
      labour_cost: Number(data.labour_cost),
      packaging_cost: Number(data.packaging_cost),
      other_direct_cost: Number(data.other_direct_cost),
    };
    try {
      let savedProduct: Product;
      if (editing) {
        savedProduct = await api<Product>(`/api/v1/products/${editing.id}`, {
          method: "PATCH",
          body: JSON.stringify({ ...payload, version: editing.version }),
        });
        setNotice({ kind: "success", text: "Product changes saved." });
      } else {
        savedProduct = await api<Product>("/api/v1/products", { method: "POST", body: JSON.stringify(payload) });
        setNotice({ kind: "success", text: "Product added." });
      }
      const photo = form.get("photo");
      if (photo instanceof File && photo.size > 0) {
        const upload = new FormData();
        upload.append("photo", photo);
        await api(`/api/v1/products/${savedProduct.id}/image`, { method: "POST", body: upload });
      }
      setShow(false);
      setEditing(null);
      await load();
    } catch (error) {
      setNotice({ kind: "error", text: error instanceof Error ? error.message : "Unable to save product." });
    }
  }

  async function removeProduct(product: Product) {
    if (!window.confirm(`Delete ${product.name}?`)) return;
    try {
      await api(`/api/v1/products/${product.id}`, { method: "DELETE" });
      setNotice({ kind: "success", text: "Product deleted." });
      await load();
    } catch (error) {
      setNotice({ kind: "error", text: error instanceof Error ? error.message : "Unable to delete product." });
    }
  }

  const statuses = ["Not Started", "Pending", "In Progress", "Waiting for Materials", "Completed", "Available for Sale", "Discontinued"];
  return <>
    <PageHeader title="Products" subtitle="Manage designs, costs, and availability" action={<button className="btn-primary flex items-center gap-2" onClick={() => { setEditing(null); setShow(true); }}><Plus size={18}/>Add Product</button>} />
    <Notice notice={notice}/>
    <div className="card overflow-hidden">
      <div className="flex flex-wrap gap-3 p-5">
        <div className="relative max-w-sm flex-1"><Search className="absolute left-3 top-3 text-brown/40" size={18}/><input className="field pl-10" placeholder="Search products..." value={search} onChange={(e) => setSearch(e.target.value)} /></div>
        <select className="field w-auto" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}><option>All</option>{statuses.map((status) => <option key={status}>{status}</option>)}</select>
        <select className="field w-auto" value={sort} onChange={(e) => setSort(e.target.value)}><option value="name">Sort: Name</option><option value="price">Sort: Price</option><option value="status">Sort: Status</option></select>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="bg-cream/70 text-brown/60"><tr><th className="p-4">Product</th><th>Category</th><th>Status</th><th>Selling price</th><th>Expected profit</th><th>Margin</th><th>Actions</th></tr></thead>
          <tbody>{filtered.map((row) => <tr key={row.id} className="border-t border-beige/30">
            <td className="p-4 font-medium"><div className="flex items-center gap-3">{row.image_path ? <img src={getAssetUrl(row.image_path)} alt={row.name} className="h-12 w-12 rounded-xl object-cover"/> : <div className="grid h-12 w-12 place-items-center rounded-xl bg-pink/20"><Flower2 size={20}/></div>}<div>{row.name}<span className="block text-xs text-brown/40">{row.product_code}</span></div></div></td>
            <td>{row.category}</td>
            <td><span className={`rounded-full px-3 py-1 ${statusStyle(row.status)}`}>{row.status}</span></td>
            <td>{formatMoney(row.selling_price)}</td>
            <td>{formatMoney(row.expected_profit)}</td>
            <td>{row.profit_margin.toFixed(1)}%</td>
            <td><div className="flex gap-2"><button className="rounded-xl p-2 hover:bg-cream" aria-label={`Edit ${row.name}`} onClick={() => { setEditing(row); setShow(true); }}><Edit3 size={17}/></button><button className="rounded-xl p-2 text-red-700 hover:bg-red-50" aria-label={`Delete ${row.name}`} onClick={() => removeProduct(row)}><Trash2 size={17}/></button></div></td>
          </tr>)}</tbody>
        </table>
        {!filtered.length && <p className="p-8 text-center text-brown/50">No products found</p>}
      </div>
    </div>
    {show && <Modal title={editing ? "Edit Product" : "Add Product"} close={() => { setShow(false); setEditing(null); }}>
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        <label>Name<input className="field mt-2" name="name" required defaultValue={editing?.name}/></label>
        <label>Category<select className="field mt-2" name="category" defaultValue={editing?.category}><option>Greeting cards</option><option>Flower pots</option><option>Keychains</option><option>Bouquets</option><option>Hair accessories</option><option>Decorations</option><option>Custom gifts</option><option>Other</option></select></label>
        <label>Status<select className="field mt-2" name="status" defaultValue={editing?.status || "Not Started"}>{statuses.map((status) => <option key={status}>{status}</option>)}</select></label>
        <label>Selling price (₹)<input className="field mt-2" name="selling_price" type="number" min="0" step=".01" required defaultValue={editing?.selling_price || 0}/></label>
        <label>Material cost (₹)<input className="field mt-2" name="material_cost" type="number" min="0" step=".01" defaultValue={editing?.material_cost || 0}/></label>
        <label>Labour cost (₹)<input className="field mt-2" name="labour_cost" type="number" min="0" step=".01" defaultValue={editing?.labour_cost || 0}/></label>
        <label>Packaging cost (₹)<input className="field mt-2" name="packaging_cost" type="number" min="0" step=".01" defaultValue={editing?.packaging_cost || 0}/></label>
        <label>Other direct cost (₹)<input className="field mt-2" name="other_direct_cost" type="number" min="0" step=".01" defaultValue={editing?.other_direct_cost || 0}/></label>
        <label className="sm:col-span-2">Description<textarea className="field mt-2" name="description" defaultValue={editing?.description}/></label>
        <label className="sm:col-span-2">Product photo (JPG, PNG, or WEBP, up to 5 MB)<input className="field mt-2" name="photo" type="file" accept=".jpg,.jpeg,.png,.webp"/></label>
        <div className="flex gap-3 sm:col-span-2"><button className="btn-primary flex-1">{editing ? "Save Changes" : "Save Product"}</button><button type="button" className="btn-secondary" onClick={() => { setShow(false); setEditing(null); }}>Cancel</button></div>
      </form>
    </Modal>}
  </>;
}

function ProductionPage() {
  const [rows, setRows] = useState<ProductionTask[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [show, setShow] = useState(false);
  const [editing, setEditing] = useState<ProductionTask | null>(null);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("All");
  const [priorityFilter, setPriorityFilter] = useState("All");
  const [deadlineFilter, setDeadlineFilter] = useState("All");
  const [selectedProductId, setSelectedProductId] = useState("");
  const [selectedProductName, setSelectedProductName] = useState("");
  const [selectedCategory, setSelectedCategory] = useState("");
  const [notice, setNotice] = useState<{ kind: "success" | "error"; text: string } | null>(null);

  const load = () => api<ProductionTask[]>("/api/v1/production/tasks").then(setRows);
  useEffect(() => {
    load().catch(console.error);
    api<Product[]>("/api/v1/products").then(setProducts).catch(console.error);
  }, []);

  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase();
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    return rows
      .filter((row) => !query || row.task_name.toLowerCase().includes(query) || row.task_number.toLowerCase().includes(query))
      .filter((row) => statusFilter === "All" || row.status === statusFilter)
      .filter((row) => priorityFilter === "All" || row.priority === priorityFilter)
      .filter((row) => {
        if (deadlineFilter === "All") return true;
        if (!row.deadline) return false;
        const deadline = new Date(`${row.deadline}T00:00:00`);
        if (deadlineFilter === "Overdue") return row.overdue;
        if (deadlineFilter === "Upcoming") return deadline >= today && deadline <= new Date(today.getTime() + 7 * 86400000);
        if (deadlineFilter === "Today") return deadline.getTime() === today.getTime();
        if (deadlineFilter === "This Week") return deadline >= today && deadline <= new Date(today.getTime() + 7 * 86400000);
        if (deadlineFilter === "This Month") return deadline.getMonth() === today.getMonth() && deadline.getFullYear() === today.getFullYear();
        return true;
      })
      .sort((a, b) => (a.deadline || "9999").localeCompare(b.deadline || "9999"));
  }, [rows, search, statusFilter, priorityFilter, deadlineFilter]);

  function openAdd() {
    setEditing(null);
    setSelectedProductId("");
    setSelectedProductName("");
    setSelectedCategory("");
    setShow(true);
  }

  function openEdit(task: ProductionTask) {
    setEditing(task);
    setSelectedProductId(task.product_id || "");
    setSelectedProductName(
      products.find((product) => product.id === task.product_id)?.name
      || task.product_name
      || "",
    );
    setSelectedCategory(task.product_category || "");
    setShow(true);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const data = Object.fromEntries(form.entries());
    const payload = {
      task_name: String(data.task_name),
      product_id: selectedProductId || null,
      product_name: selectedProductName || null,
      product_category: selectedCategory || null,
      required_quantity: Number(data.required_quantity),
      completed_quantity: Number(data.completed_quantity),
      status: String(data.status),
      priority: String(data.priority),
      start_date: data.start_date ? String(data.start_date) : null,
      deadline: data.deadline ? String(data.deadline) : null,
      notes: data.notes ? String(data.notes) : null,
    };
    try {
      if (editing) {
        await api(`/api/v1/production/tasks/${editing.id}`, {
          method: "PATCH",
          body: JSON.stringify({ ...payload, version: editing.version }),
        });
        setNotice({ kind: "success", text: "Production task updated." });
      } else {
        await api("/api/v1/production/tasks", { method: "POST", body: JSON.stringify(payload) });
        setNotice({ kind: "success", text: "Production task added." });
      }
      setShow(false);
      setEditing(null);
      await load();
    } catch (error) {
      setNotice({ kind: "error", text: error instanceof Error ? error.message : "Unable to save production task." });
    }
  }

  async function removeTask(task: ProductionTask) {
    if (!window.confirm(`Delete ${task.task_name}?`)) return;
    try {
      await api(`/api/v1/production/tasks/${task.id}`, { method: "DELETE" });
      setNotice({ kind: "success", text: "Production task deleted." });
      await load();
    } catch (error) {
      setNotice({ kind: "error", text: error instanceof Error ? error.message : "Unable to delete production task." });
    }
  }

  const statuses = ["Not Started", "Pending", "In Progress", "Waiting for Materials", "Completed", "Delayed", "Cancelled"];
  const priorities = ["Low", "Medium", "High", "Urgent"];
  return <>
    <PageHeader title="Production" subtitle="Track quantities, priorities, and deadlines" action={<button className="btn-primary flex items-center gap-2" onClick={openAdd}><Plus size={18}/>Add Production</button>} />
    <Notice notice={notice}/>
    <div className="card mb-5 flex flex-wrap gap-3 p-5">
      <div className="relative max-w-sm flex-1"><Search className="absolute left-3 top-3 text-brown/40" size={18}/><input className="field pl-10" placeholder="Search production tasks..." value={search} onChange={(e) => setSearch(e.target.value)} /></div>
      <select className="field w-auto" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}><option>All</option>{statuses.map((status) => <option key={status}>{status}</option>)}</select>
      <select className="field w-auto" value={priorityFilter} onChange={(e) => setPriorityFilter(e.target.value)}><option>All</option>{priorities.map((priority) => <option key={priority}>{priority}</option>)}</select>
      <select className="field w-auto" value={deadlineFilter} onChange={(e) => setDeadlineFilter(e.target.value)}><option>All</option><option>Today</option><option>Upcoming</option><option>This Week</option><option>This Month</option><option>Overdue</option></select>
    </div>
    <div className="grid gap-4 lg:grid-cols-2">
      {filtered.map((task) => <article key={task.id} className="card p-5">
        <div className="flex items-start justify-between gap-3"><div><p className="font-semibold">{task.task_name}</p><p className="text-xs text-brown/40">{task.task_number}</p><p className="mt-2 text-sm text-brown/60">{task.product_name || "Selected product"} · {task.priority}</p></div><span className={`rounded-full px-3 py-1 text-xs ${statusStyle(task.status)}`}>{task.status}</span></div>
        <div className="mt-5 h-2 rounded-full bg-beige/40"><div className="h-full rounded-full bg-sage" style={{ width: `${Math.min(100, task.progress_percentage)}%` }}/></div>
        <div className="mt-3 flex flex-wrap justify-between gap-2 text-xs text-brown/50"><span>{task.completed_quantity} / {task.required_quantity} completed</span><span>{task.remaining_quantity} remaining · {task.progress_percentage.toFixed(1)}%</span></div>
        <div className="mt-4 flex items-center justify-between"><span className={`text-xs ${task.overdue ? "font-semibold text-red-700" : "text-brown/50"}`}>{task.overdue ? "Overdue" : task.deadline ? `Deadline ${task.deadline}` : "No deadline"}</span><div className="flex gap-2"><button className="rounded-xl p-2 hover:bg-cream" aria-label={`Edit ${task.task_name}`} onClick={() => openEdit(task)}><Edit3 size={17}/></button><button className="rounded-xl p-2 text-red-700 hover:bg-red-50" aria-label={`Delete ${task.task_name}`} onClick={() => removeTask(task)}><Trash2 size={17}/></button></div></div>
      </article>)}
    </div>
    {!filtered.length && <div className="card p-10 text-center text-brown/50">No production tasks found</div>}
    {show && <Modal title={editing ? "Edit Production" : "Add Production"} close={() => { setShow(false); setEditing(null); }}>
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        <label className="sm:col-span-2">Production task name<input className="field mt-2" name="task_name" required defaultValue={editing?.task_name}/></label>
        <label>Product name<input
          className="field mt-2"
          name="product_name"
          list="production-product-options"
          required
          value={selectedProductName}
          placeholder="Select an existing product or type a new one"
          onChange={(e) => {
            const name = e.target.value;
            const product = products.find((row) => row.name.toLowerCase() === name.trim().toLowerCase());
            setSelectedProductId(product?.id || "");
            setSelectedProductName(name);
            setSelectedCategory(product?.category || "");
          }}
        /><datalist id="production-product-options">{products.map((product) => <option key={product.id} value={product.name}/>)}</datalist></label>
        <label>Product category<input className="field mt-2" name="product_category" value={selectedCategory} placeholder="Type a category for a custom product" onChange={(e) => setSelectedCategory(e.target.value)}/></label>
        <label>Required quantity<input className="field mt-2" name="required_quantity" type="number" min="1" step="1" required defaultValue={editing?.required_quantity || 1}/></label>
        <label>Completed quantity<input className="field mt-2" name="completed_quantity" type="number" min="0" step="1" required defaultValue={editing?.completed_quantity || 0}/></label>
        <label>Start date<input className="field mt-2" name="start_date" type="date" defaultValue={editing?.start_date || ""}/></label>
        <label>Deadline<input className="field mt-2" name="deadline" type="date" defaultValue={editing?.deadline || ""}/></label>
        <label>Priority<select className="field mt-2" name="priority" defaultValue={editing?.priority || "Medium"}>{priorities.map((priority) => <option key={priority}>{priority}</option>)}</select></label>
        <label>Production status<select className="field mt-2" name="status" defaultValue={editing?.status || "Not Started"}>{statuses.map((status) => <option key={status}>{status}</option>)}</select></label>
        <label className="sm:col-span-2">Notes<textarea className="field mt-2" name="notes" defaultValue={editing?.notes || ""}/></label>
        <div className="flex gap-3 sm:col-span-2"><button className="btn-primary flex-1">{editing ? "Save Changes" : "Save Production"}</button><button type="button" className="btn-secondary" onClick={() => { setShow(false); setEditing(null); }}>Cancel</button></div>
      </form>
    </Modal>}
  </>;
}

function InventoryPage() {
  const [rows, setRows] = useState<Material[]>([]);
  const [show, setShow] = useState(false);
  const load = () => api<Material[]>("/api/v1/materials").then(setRows);
  useEffect(() => { load().catch(console.error); }, []);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    await api("/api/v1/materials", { method: "POST", body: JSON.stringify(Object.fromEntries(form.entries())) });
    setShow(false); load();
  }
  return <>
    <PageHeader title="Inventory" subtitle="Consumable materials and stock levels" action={<button className="btn-primary flex items-center gap-2" onClick={() => setShow(true)}><Plus size={18}/>Add material</button>} />
    <div className="card overflow-hidden"><table className="w-full text-left text-sm"><thead className="bg-cream/70"><tr><th className="p-4">Material</th><th>Unit</th><th>Available</th><th>Minimum</th><th>Status</th></tr></thead><tbody>{rows.map((row) => <tr key={row.id} className="border-t border-beige/30"><td className="p-4 font-medium">{row.name}</td><td>{row.unit}</td><td>{row.available_stock}</td><td>{row.minimum_stock_level}</td><td><span className={`rounded-full px-3 py-1 ${row.available_stock <= row.minimum_stock_level ? "bg-pink/40" : "bg-sage/20"}`}>{row.available_stock <= row.minimum_stock_level ? "Low" : "Healthy"}</span></td></tr>)}</tbody></table></div>
    {show && <Modal title="Add material" close={() => setShow(false)}><form onSubmit={submit} className="grid gap-4 sm:grid-cols-2"><label>Name<input className="field mt-2" name="name" required/></label><label>Unit<input className="field mt-2" name="unit" required placeholder="pieces, metres..."/></label><label>Opening stock<input className="field mt-2" name="opening_stock" type="number" step=".0001" defaultValue="0"/></label><label>Minimum stock<input className="field mt-2" name="minimum_stock_level" type="number" step=".0001" defaultValue="0"/></label><label>Purchase price<input className="field mt-2" name="default_purchase_price" type="number" step=".0001" defaultValue="0"/></label><label>Category<input className="field mt-2" name="category" defaultValue="Consumable"/></label><button className="btn-primary sm:col-span-2">Save material</button></form></Modal>}
  </>;
}

function FinancePage() {
  const [kind, setKind] = useState<"expense" | "investment">("expense");
  const [rows, setRows] = useState<Array<{ id: string; name: string; amount: number; expense_date?: string; investment_date?: string }>>([]);
  const load = () => api<Array<{ id: string; name: string; amount: number; expense_date?: string; investment_date?: string }>>(kind === "expense" ? "/api/v1/expenses" : "/api/v1/investments").then(setRows);
  useEffect(() => { load().catch(console.error); }, [kind]);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const data = Object.fromEntries(form.entries());
    await api(kind === "expense" ? "/api/v1/expenses" : "/api/v1/investments", { method: "POST", body: JSON.stringify(data) });
    event.currentTarget.reset(); load();
  }
  return <>
    <PageHeader title="Investment & Expenses" subtitle="Keep capital and operating costs separate" />
    <div className="mb-5 flex gap-2"><button className={kind === "expense" ? "btn-primary" : "btn-secondary"} onClick={() => setKind("expense")}>Expenses</button><button className={kind === "investment" ? "btn-primary" : "btn-secondary"} onClick={() => setKind("investment")}>Investments</button></div>
    <div className="grid gap-5 lg:grid-cols-3"><form onSubmit={submit} className="card space-y-4 p-6"><h2 className="font-semibold">Add {kind}</h2><input className="field" name="name" required placeholder="Name"/><input className="field" name="amount" type="number" step=".01" required placeholder="Amount"/><input className="field" name={kind === "expense" ? "expense_date" : "investment_date"} type="date" required/>{kind === "expense" && <><input className="field" name="category" required placeholder="Category"/><input className="field" name="payment_method" required placeholder="Payment method"/></>}<button className="btn-primary w-full">Save</button></form><div className="card p-6 lg:col-span-2"><h2 className="mb-4 font-semibold">Recent records</h2>{rows.map((row) => <div key={row.id} className="flex justify-between border-b border-beige/30 py-4"><span>{row.name}</span><strong>{formatMoney(row.amount)}</strong></div>)}{!rows.length && <p className="text-sm text-brown/50">No records</p>}</div></div>
  </>;
}

function CostCalculatorPage() {
  const [values, setValues] = useState({ material_cost: "0", labour_cost: "0", packaging_cost: "0", other_direct_cost: "0", selling_price: "0", target_margin: "40", quantity: "1" });
  const [result, setResult] = useState<Record<string, number> | null>(null);
  async function calculate(event: FormEvent) {
    event.preventDefault();
    const payload = Object.fromEntries(
      Object.entries(values).map(([key, value]) => [key, Number(value)]),
    );
    setResult(
      await api("/api/v1/cost-calculator", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    );
  }
  return <><PageHeader title="Cost Calculator" subtitle="Estimate direct costs and suggested selling price"/><form onSubmit={calculate} className="grid gap-5 lg:grid-cols-2"><section className="card grid gap-4 p-6 sm:grid-cols-2">{Object.entries(values).map(([key, value]) => <label key={key} className="text-sm font-medium">{key.replaceAll("_", " ").replace(/\b\w/g, (c) => c.toUpperCase())}<input className="field mt-2" type="number" step=".01" value={value} onChange={(e) => setValues({ ...values, [key]: e.target.value })}/></label>)}<button className="btn-primary sm:col-span-2">Calculate</button></section><section className="card p-6"><h2 className="text-lg font-semibold">Calculation</h2>{result ? <div className="mt-5 space-y-4">{Object.entries(result).map(([key, value]) => <div key={key} className="flex justify-between border-b border-beige/30 pb-3"><span className="text-sm capitalize">{key.replaceAll("_", " ")}</span><strong>{key.includes("margin") ? `${Number(value).toFixed(1)}%` : formatMoney(value)}</strong></div>)}</div> : <p className="mt-5 text-sm text-brown/50">Enter assumptions and calculate.</p>}</section></form></>;
}

function OrdersPage() {
  const [rows, setRows] = useState<Order[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [show, setShow] = useState(false);
  const [editing, setEditing] = useState<Order | null>(null);
  const [paymentOrder, setPaymentOrder] = useState<Order | null>(null);
  const [search, setSearch] = useState("");
  const [paymentFilter, setPaymentFilter] = useState("All");
  const [statusFilter, setStatusFilter] = useState("All");
  const [quantity, setQuantity] = useState(1);
  const [sellingPrice, setSellingPrice] = useState(0);
  const [advance, setAdvance] = useState(0);
  const [notice, setNotice] = useState<{ kind: "success" | "error"; text: string } | null>(null);
  const load = () => api<Order[]>("/api/v1/orders").then(setRows);
  useEffect(() => {
    load().catch(console.error);
    api<Product[]>("/api/v1/products").then(setProducts).catch(console.error);
  }, []);
  const filtered = useMemo(() => rows.filter((row) => {
    const query = search.toLowerCase();
    return (!query || row.customer_name.toLowerCase().includes(query) || row.order_number.toLowerCase().includes(query))
      && (paymentFilter === "All" || row.payment_status === paymentFilter)
      && (statusFilter === "All" || row.order_status === statusFilter);
  }), [rows, search, paymentFilter, statusFilter]);
  const total = quantity * sellingPrice;
  const remaining = Math.max(total - advance, 0);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const data = Object.fromEntries(form.entries());
    const payload = {
      customer_id: editing?.id ? undefined : undefined,
      customer_name: String(data.customer_name),
      customer_phone: String(data.customer_phone),
      order_date: String(data.order_date),
      expected_delivery_date: data.delivery_deadline ? String(data.delivery_deadline) : null,
      customization_requirements: data.customization ? String(data.customization) : null,
      delivery_address: data.delivery_address ? String(data.delivery_address) : null,
      delivery_method: String(data.delivery_method),
      advance_payment: Number(data.advance_payment),
      order_status: String(data.order_status),
      notes: data.notes ? String(data.notes) : null,
      items: [{ product_id: String(data.product_id), quantity: Number(data.quantity), unit_price: Number(data.selling_price), customization: data.customization ? String(data.customization) : null }],
    };
    try {
      if (editing) {
        await api(`/api/v1/orders/${editing.id}`, {
          method: "PATCH",
          body: JSON.stringify({ ...payload, version: editing.version }),
        });
      } else {
        await api("/api/v1/orders", { method: "POST", body: JSON.stringify(payload) });
      }
      setNotice({ kind: "success", text: editing ? "Order updated." : "Order added." });
      setShow(false); setEditing(null); await load();
    } catch (error) {
      setNotice({ kind: "error", text: error instanceof Error ? error.message : "Unable to save order." });
    }
  }
  async function recordPayment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!paymentOrder) return;
    const form = new FormData(event.currentTarget);
    const data = Object.fromEntries(form.entries());
    try {
      await api(`/api/v1/orders/${paymentOrder.id}/payments`, {
        method: "POST",
        body: JSON.stringify({
          amount: Number(data.amount),
          payment_type: String(data.payment_type),
          payment_method: String(data.payment_method),
          reference: data.reference ? String(data.reference) : null,
          notes: data.notes ? String(data.notes) : null,
          idempotency_key: `${paymentOrder.id}-${Date.now()}`,
        }),
      });
      setNotice({ kind: "success", text: "Payment recorded." });
      setPaymentOrder(null); await load();
    } catch (error) {
      setNotice({ kind: "error", text: error instanceof Error ? error.message : "Unable to record payment." });
    }
  }
  async function removeOrder(order: Order) {
    if (!window.confirm(`Delete ${order.order_number}?`)) return;
    try {
      await api(`/api/v1/orders/${order.id}`, { method: "DELETE" });
      setNotice({ kind: "success", text: "Order deleted." }); await load();
    } catch (error) {
      setNotice({ kind: "error", text: error instanceof Error ? error.message : "Unable to delete order." });
    }
  }
  const orderStatuses = ["New", "Confirmed", "In Production", "Ready", "Shipped", "Delivered", "Cancelled"];
  const paymentStatuses = ["Unpaid", "Partially Paid", "Fully Paid", "Refunded"];
  return <>
    <PageHeader title="Orders" subtitle="Customer orders, payments, delivery and production" action={<button className="btn-primary flex items-center gap-2" onClick={() => { setEditing(null); setShow(true); }}><Plus size={18}/>Add Order</button>} />
    <Notice notice={notice}/>
    <div className="card mb-5 flex flex-wrap gap-3 p-5">
      <div className="relative max-w-sm flex-1"><Search className="absolute left-3 top-3 text-brown/40" size={18}/><input className="field pl-10" placeholder="Search customer or order ID..." value={search} onChange={(e) => setSearch(e.target.value)} /></div>
      <select className="field w-auto" value={paymentFilter} onChange={(e) => setPaymentFilter(e.target.value)}><option>All</option>{paymentStatuses.map((status) => <option key={status}>{status}</option>)}</select>
      <select className="field w-auto" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}><option>All</option>{orderStatuses.map((status) => <option key={status}>{status}</option>)}</select>
    </div>
    <div className="card overflow-hidden"><table className="w-full text-left text-sm"><thead className="bg-cream/70"><tr><th className="p-4">Order</th><th>Customer</th><th>Amount</th><th>Paid</th><th>Outstanding</th><th>Payment</th><th>Status</th><th>Actions</th></tr></thead><tbody>{filtered.map((order) => {
      const overdue = order.expected_delivery_date && order.order_status !== "Delivered" && order.order_status !== "Cancelled" && new Date(order.expected_delivery_date) < new Date();
      return <tr key={order.id} className={`border-t border-beige/30 ${overdue ? "bg-red-50" : ""}`}><td className="p-4 font-medium">{order.order_number}<span className="block text-xs text-brown/40">{order.expected_delivery_date || "No deadline"}</span></td><td>{order.customer_name}<span className="block text-xs text-brown/40">{order.customer_phone}</span></td><td>{formatMoney(order.total_value)}</td><td>{formatMoney(order.amount_paid)}</td><td>{formatMoney(order.outstanding_balance)}</td><td><span className={`rounded-full px-3 py-1 ${statusStyle(order.payment_status)}`}>{order.payment_status}</span></td><td>{order.order_status}</td><td><div className="flex gap-2"><button className="rounded-xl p-2 hover:bg-cream" onClick={() => setPaymentOrder(order)} aria-label={`Record payment ${order.order_number}`}><ReceiptIndianRupee size={17}/></button><button className="rounded-xl p-2 hover:bg-cream" onClick={() => { setEditing(order); setShow(true); }} aria-label={`Edit ${order.order_number}`}><Edit3 size={17}/></button><button className="rounded-xl p-2 text-red-700 hover:bg-red-50" onClick={() => removeOrder(order)} aria-label={`Delete ${order.order_number}`}><Trash2 size={17}/></button></div></td></tr>;
    })}</tbody></table>{!filtered.length && <p className="p-10 text-center text-brown/50">No orders found</p>}</div>
    {show && <Modal title={editing ? "Edit Order" : "Add Order"} close={() => { setShow(false); setEditing(null); }}><form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
      <div className="sm:col-span-2 rounded-2xl bg-cream/70 p-4 text-sm"><strong>Order ID:</strong> {editing?.order_number || "Generated automatically"}</div>
      <label>Customer name<input className="field mt-2" name="customer_name" required defaultValue={editing?.customer_name}/></label>
      <label>Customer phone number<input className="field mt-2" name="customer_phone" required defaultValue={editing?.customer_phone}/></label>
      <label>Order date<input className="field mt-2" name="order_date" type="date" required defaultValue={editing?.order_date}/></label>
      <label>Delivery deadline<input className="field mt-2" name="delivery_deadline" type="date" defaultValue={editing?.expected_delivery_date || ""}/></label>
      <label>Product<select className="field mt-2" name="product_id" required defaultValue={editing?.items[0]?.product_id} onChange={(e) => { const product = products.find((p) => p.id === e.target.value); setSellingPrice(product?.selling_price || 0); }}>{products.map((product) => <option key={product.id} value={product.id}>{product.name}</option>)}</select></label>
      <label>Quantity<input className="field mt-2" name="quantity" type="number" min="1" required value={quantity} onChange={(e) => setQuantity(Number(e.target.value))}/></label>
      <label>Selling price (₹)<input className="field mt-2" name="selling_price" type="number" min="0" step=".01" required value={sellingPrice} onChange={(e) => setSellingPrice(Number(e.target.value))}/></label>
      <label>Total order amount (₹)<input className="field mt-2" value={total.toFixed(2)} readOnly/></label>
      <label>Advance payment (₹)<input className="field mt-2" name="advance_payment" type="number" min="0" step=".01" value={advance} onChange={(e) => setAdvance(Number(e.target.value))}/></label>
      <label>Remaining balance (₹)<input className="field mt-2" value={remaining.toFixed(2)} readOnly/></label>
      <label>Delivery address<input className="field mt-2" name="delivery_address" defaultValue={editing?.delivery_address || ""}/></label>
      <label>Delivery method<select className="field mt-2" name="delivery_method" defaultValue={editing?.delivery_method || "Pickup"}><option>Pickup</option><option>Local delivery</option><option>Courier</option><option>Shipping</option></select></label>
      <label>Order status<select className="field mt-2" name="order_status" defaultValue={editing?.order_status || "New"}>{orderStatuses.map((status) => <option key={status}>{status}</option>)}</select></label>
      <label className="sm:col-span-2">Customization details<textarea className="field mt-2" name="customization" defaultValue={editing?.customization_requirements || ""}/></label>
      <label className="sm:col-span-2">Notes<textarea className="field mt-2" name="notes" defaultValue={editing?.notes || ""}/></label>
      <div className="flex gap-3 sm:col-span-2"><button className="btn-primary flex-1">{editing ? "Save Changes" : "Save Order"}</button><button type="button" className="btn-secondary" onClick={() => { setShow(false); setEditing(null); }}>Cancel</button></div>
    </form></Modal>}
    {paymentOrder && <Modal title={`Record payment — ${paymentOrder.order_number}`} close={() => setPaymentOrder(null)}><form onSubmit={recordPayment} className="grid gap-4 sm:grid-cols-2"><label>Amount (₹)<input className="field mt-2" name="amount" type="number" min=".01" step=".01" required/></label><label>Type<select className="field mt-2" name="payment_type"><option>Payment</option><option>Refund</option></select></label><label>Payment method<select className="field mt-2" name="payment_method"><option>Cash</option><option>UPI</option><option>Bank Transfer</option><option>Card</option></select></label><label>Reference<input className="field mt-2" name="reference"/></label><label className="sm:col-span-2">Notes<textarea className="field mt-2" name="notes"/></label><button className="btn-primary sm:col-span-2">Record Payment</button></form></Modal>}
  </>;
}

function PurchasesPage() {
  const [rows, setRows] = useState<Purchase[]>([]);
  const [show, setShow] = useState(false);
  const [editing, setEditing] = useState<Purchase | null>(null);
  const [search, setSearch] = useState("");
  const [supplierFilter, setSupplierFilter] = useState("All");
  const [sort, setSort] = useState("date");
  const [quantity, setQuantity] = useState(1);
  const [unitPrice, setUnitPrice] = useState(0);
  const [notice, setNotice] = useState<{ kind: "success" | "error"; text: string } | null>(null);

  const load = () => api<Purchase[]>("/api/v1/purchases").then(setRows);
  useEffect(() => { load().catch(console.error); }, []);

  const suppliers = useMemo(() => ["All", ...Array.from(new Set(rows.map((row) => row.supplier).filter(Boolean)))], [rows]);
  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase();
    return rows
      .filter((row) => !query || row.purchase_number.toLowerCase().includes(query) || row.items.some((item) => item.material_name.toLowerCase().includes(query)))
      .filter((row) => supplierFilter === "All" || row.supplier === supplierFilter)
      .sort((a, b) => sort === "amount" ? b.total_amount - a.total_amount : b.purchase_date.localeCompare(a.purchase_date));
  }, [rows, search, supplierFilter, sort]);

  function openAdd() {
    setEditing(null);
    setQuantity(1);
    setUnitPrice(0);
    setShow(true);
  }

  function openEdit(purchase: Purchase) {
    setEditing(purchase);
    setQuantity(purchase.items[0]?.quantity || 1);
    setUnitPrice(purchase.items[0]?.unit_cost || 0);
    setShow(true);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const data = Object.fromEntries(form.entries());
    const item = editing?.items[0];
    const payload = {
      supplier: data.supplier ? String(data.supplier) : null,
      purchase_date: String(data.purchase_date),
      payment_method: String(data.payment_method),
      notes: data.notes ? String(data.notes) : null,
      receipt_path: editing?.receipt_path || null,
      items: [{
        material_id: item?.material_id || null,
        material_name: String(data.material_name),
        category: String(data.category),
        unit: String(data.unit),
        quantity: Number(data.quantity),
        unit_cost: Number(data.unit_price),
      }],
    };
    try {
      const saved = editing
        ? await api<Purchase>(`/api/v1/purchases/${editing.id}`, { method: "PATCH", body: JSON.stringify(payload) })
        : await api<Purchase>("/api/v1/purchases", { method: "POST", body: JSON.stringify(payload) });
      const receipt = form.get("receipt");
      if (receipt instanceof File && receipt.size > 0) {
        const upload = new FormData();
        upload.append("receipt", receipt);
        await api(`/api/v1/purchases/${saved.id}/receipt`, { method: "POST", body: upload });
      }
      setNotice({ kind: "success", text: editing ? "Purchase changes saved." : "Purchase added and inventory updated." });
      setShow(false);
      setEditing(null);
      await load();
    } catch (error) {
      setNotice({ kind: "error", text: error instanceof Error ? error.message : "Unable to save purchase." });
    }
  }

  async function removePurchase(purchase: Purchase) {
    if (!window.confirm(`Delete ${purchase.purchase_number}? Inventory will be adjusted.`)) return;
    try {
      await api(`/api/v1/purchases/${purchase.id}`, { method: "DELETE" });
      setNotice({ kind: "success", text: "Purchase deleted and inventory adjusted." });
      await load();
    } catch (error) {
      setNotice({ kind: "error", text: error instanceof Error ? error.message : "Unable to delete purchase." });
    }
  }

  const total = calculatePurchaseTotal(quantity, unitPrice);
  return <>
    <PageHeader title="Purchases" subtitle="Purchase history and automatic stock updates" action={<button className="btn-primary flex items-center gap-2" onClick={openAdd}><Plus size={18}/>Add Purchase</button>} />
    <Notice notice={notice}/>
    <div className="card mb-5 flex flex-wrap gap-3 p-5">
      <div className="relative max-w-sm flex-1"><Search className="absolute left-3 top-3 text-brown/40" size={18}/><input className="field pl-10" placeholder="Search purchase or material..." value={search} onChange={(e) => setSearch(e.target.value)} /></div>
      <select className="field w-auto" value={supplierFilter} onChange={(e) => setSupplierFilter(e.target.value)}>{suppliers.map((supplier) => <option key={supplier}>{supplier}</option>)}</select>
      <select className="field w-auto" value={sort} onChange={(e) => setSort(e.target.value)}><option value="date">Sort: Date</option><option value="amount">Sort: Amount</option></select>
    </div>
    <div className="card overflow-hidden">
      <table className="w-full text-left text-sm"><thead className="bg-cream/70"><tr><th className="p-4">Purchase</th><th>Material</th><th>Date</th><th>Amount</th><th>Supplier</th><th>Actions</th></tr></thead>
        <tbody>{filtered.map((purchase) => <tr key={purchase.id} className="border-t border-beige/30">
          <td className="p-4 font-medium">{purchase.purchase_number}<span className="block text-xs text-brown/40">{purchase.payment_method}</span></td>
          <td>{purchase.items.map((item) => `${item.material_name} · ${item.quantity} ${item.unit}`).join(", ")}</td>
          <td>{purchase.purchase_date}</td><td>{formatMoney(purchase.total_amount)}</td><td>{purchase.supplier || "—"}</td>
          <td><div className="flex gap-2"><button className="rounded-xl p-2 hover:bg-cream" aria-label={`Edit ${purchase.purchase_number}`} onClick={() => openEdit(purchase)}><Edit3 size={17}/></button><button className="rounded-xl p-2 text-red-700 hover:bg-red-50" aria-label={`Delete ${purchase.purchase_number}`} onClick={() => removePurchase(purchase)}><Trash2 size={17}/></button></div></td>
        </tr>)}</tbody>
      </table>
      {!filtered.length && <p className="p-10 text-center text-brown/50">No purchases found</p>}
    </div>
    {show && <Modal title={editing ? "Edit Purchase" : "Add Purchase"} close={() => { setShow(false); setEditing(null); }}>
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        <div className="sm:col-span-2 rounded-2xl bg-cream/70 p-4 text-sm"><strong>Purchase ID:</strong> {editing?.purchase_number || "Generated automatically"}</div>
        <label>Material name<input className="field mt-2" name="material_name" required defaultValue={editing?.items[0]?.material_name}/></label>
        <label>Material category<input className="field mt-2" name="category" required defaultValue={editing?.items[0]?.category || "Consumable"}/></label>
        <label>Quantity purchased<input className="field mt-2" name="quantity" type="number" min=".0001" step=".0001" required value={quantity} onChange={(e) => setQuantity(Number(e.target.value || 0))}/></label>
        <label>Unit of measurement<input className="field mt-2" name="unit" required defaultValue={editing?.items[0]?.unit || "pieces"}/></label>
        <label>Unit price (₹)<input className="field mt-2" name="unit_price" type="number" min="0" step=".01" required value={unitPrice} onChange={(e) => setUnitPrice(Number(e.target.value || 0))}/></label>
        <label>Total purchase amount (₹)<input className="field mt-2" name="total_amount" aria-live="polite" value={total.toFixed(2)} readOnly/></label>
        <label>Supplier name<input className="field mt-2" name="supplier" defaultValue={editing?.supplier || ""}/></label>
        <label>Purchase date<input className="field mt-2" name="purchase_date" type="date" required defaultValue={editing?.purchase_date}/></label>
        <label>Payment method<select className="field mt-2" name="payment_method" defaultValue={editing?.payment_method || "Cash"}><option>Cash</option><option>UPI</option><option>Bank Transfer</option><option>Card</option><option>Other</option></select></label>
        <label className="sm:col-span-2">Notes<textarea className="field mt-2" name="notes" defaultValue={editing?.notes || ""}/></label>
        <label className="sm:col-span-2">Receipt upload (optional)<input className="field mt-2" name="receipt" type="file" accept=".jpg,.jpeg,.png,.webp,.pdf"/></label>
        <div className="flex gap-3 sm:col-span-2"><button className="btn-primary flex-1">{editing ? "Save Changes" : "Save Purchase"}</button><button type="button" className="btn-secondary" onClick={() => { setShow(false); setEditing(null); }}>Cancel</button></div>
      </form>
    </Modal>}
  </>;
}

function SalesPage() {
  const [rows, setRows] = useState<Array<{ id: string; sale_number: string; sale_date: string; gross_amount: number; net_revenue: number; profit: number; order_number: string; customer_name: string; items: Array<{ product_name: string; quantity: number; line_total: number }> }>>([]);
  const [summary, setSummary] = useState<{ total_sales: number; total_revenue: number; money_received: number; outstanding: number } | null>(null);
  const [search, setSearch] = useState("");
  useEffect(() => {
    api<typeof rows>("/api/v1/sales").then(setRows).catch(console.error);
    api<typeof summary>("/api/v1/sales/summary").then(setSummary).catch(console.error);
  }, []);
  const filtered = rows.filter((row) => !search || row.customer_name.toLowerCase().includes(search.toLowerCase()) || row.order_number.toLowerCase().includes(search.toLowerCase()) || row.sale_number.toLowerCase().includes(search.toLowerCase()));
  return <>
    <PageHeader title="Sales" subtitle="Revenue, cash received, outstanding balances and product sales" action={<button className="btn-secondary flex items-center gap-2" onClick={() => download("/api/v1/exports/csv?entity=sales", "sales.csv").catch(console.error)}><Download size={18}/>Export CSV</button>} />
    {summary && <div className="mb-5 grid gap-4 sm:grid-cols-2 xl:grid-cols-4"><StatCard label="Total sales" value={formatMoney(summary.total_sales)} detail="Gross order value" icon={ShoppingBag}/><StatCard label="Revenue" value={formatMoney(summary.total_revenue)} detail="Recognized at delivery" icon={TrendingUp}/><StatCard label="Money received" value={formatMoney(summary.money_received)} detail="Actual cash collection" icon={ReceiptIndianRupee}/><StatCard label="Outstanding" value={formatMoney(summary.outstanding)} detail="Customer balance" icon={CircleDollarSign}/></div>}
    <div className="card mb-5 p-5"><div className="relative max-w-sm"><Search className="absolute left-3 top-3 text-brown/40" size={18}/><input className="field pl-10" placeholder="Search sales..." value={search} onChange={(e) => setSearch(e.target.value)} /></div></div>
    <div className="card overflow-hidden"><table className="w-full text-left text-sm"><thead className="bg-cream/70"><tr><th className="p-4">Sale</th><th>Customer</th><th>Date</th><th>Products</th><th>Revenue</th><th>Profit</th></tr></thead><tbody>{filtered.map((sale) => <tr key={sale.id} className="border-t border-beige/30"><td className="p-4 font-medium">{sale.sale_number}<span className="block text-xs text-brown/40">{sale.order_number}</span></td><td>{sale.customer_name}</td><td>{sale.sale_date}</td><td>{sale.items.map((item) => `${item.product_name} × ${item.quantity}`).join(", ")}</td><td>{formatMoney(sale.net_revenue)}</td><td>{formatMoney(sale.profit)}</td></tr>)}</tbody></table>{!filtered.length && <p className="p-10 text-center text-brown/50">No sales found</p>}</div>
  </>;
}

function GenericPage({ title, subtitle }: { title: string; subtitle: string }) {
  return <><PageHeader title={title} subtitle={subtitle}/><div className="card p-10 text-center"><Boxes className="mx-auto text-sage" size={36}/><p className="mt-4 text-brown/60">This module is connected to the database and ready for detailed workflow entry.</p></div></>;
}

function CalendarPage() {
  const [events, setEvents] = useState<CalendarEvent[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [orders, setOrders] = useState<Order[]>([]);
  const [view, setView] = useState("Upcoming");
  const [show, setShow] = useState(false);
  const [editing, setEditing] = useState<CalendarEvent | null>(null);
  const [notice, setNotice] = useState<{ kind: "success" | "error"; text: string } | null>(null);
  const load = () => api<CalendarEvent[]>(`/api/v1/calendar/events?view=${encodeURIComponent(view)}`).then(setEvents);
  useEffect(() => {
    load().catch(console.error);
    api<Product[]>("/api/v1/products").then(setProducts).catch(console.error);
    api<Order[]>("/api/v1/orders").then(setOrders).catch(console.error);
  }, [view]);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const data = Object.fromEntries(form.entries());
    const payload = {
      title: String(data.title),
      category: String(data.category),
      priority: String(data.priority),
      start_date: String(data.start_date),
      deadline: data.deadline ? String(data.deadline) : null,
      related_product_id: data.related_product_id ? String(data.related_product_id) : null,
      related_order_id: data.related_order_id ? String(data.related_order_id) : null,
      status: String(data.status),
      description: data.description ? String(data.description) : null,
    };
    try {
      if (editing) {
        await api(`/api/v1/calendar/events/${editing.id}`, { method: "PATCH", body: JSON.stringify({ ...payload, version: editing.version }) });
      } else {
        await api("/api/v1/calendar/events", { method: "POST", body: JSON.stringify(payload) });
      }
      setNotice({ kind: "success", text: editing ? "Event updated." : "Event added." });
      setShow(false); setEditing(null); await load();
    } catch (error) {
      setNotice({ kind: "error", text: error instanceof Error ? error.message : "Unable to save event." });
    }
  }
  async function removeEvent(event: CalendarEvent) {
    if (!window.confirm(`Delete ${event.title}?`)) return;
    try {
      await api(`/api/v1/calendar/events/${event.id}`, { method: "DELETE" });
      setNotice({ kind: "success", text: "Event deleted." }); await load();
    } catch (error) {
      setNotice({ kind: "error", text: error instanceof Error ? error.message : "Unable to delete event." });
    }
  }
  async function completeEvent(event: CalendarEvent) {
    try {
      await api(`/api/v1/calendar/events/${event.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          title: event.title,
          category: event.category,
          priority: event.priority,
          start_date: event.starts_at.slice(0, 10),
          deadline: event.ends_at ? event.ends_at.slice(0, 10) : null,
          related_product_id: event.related_product_id,
          related_order_id: event.related_order_id,
          status: "Completed",
          description: event.notes,
          version: event.version,
        }),
      });
      setNotice({ kind: "success", text: "Event completed." }); await load();
    } catch (error) {
      setNotice({ kind: "error", text: error instanceof Error ? error.message : "Unable to complete event." });
    }
  }
  const categories = ["Production", "Order delivery", "Material purchase", "Photoshoot", "Packaging", "Shipping", "Business reminder", "Other"];
  const priorities = ["Low", "Medium", "High", "Urgent"];
  const statuses = ["Scheduled", "In Progress", "Completed", "Cancelled"];
  return <>
    <PageHeader title="Calendar & Deadlines" subtitle="Asia/Kolkata timezone · Production, orders and business reminders" action={<button className="btn-primary flex items-center gap-2" onClick={() => { setEditing(null); setShow(true); }}><Plus size={18}/>Add Event</button>} />
    <Notice notice={notice}/>
    <div className="card mb-5 flex flex-wrap gap-3 p-5">
      {["Monthly", "Weekly", "Daily", "Upcoming", "Overdue", "Completed"].map((item) => <button key={item} className={view === item ? "btn-primary" : "btn-secondary"} onClick={() => setView(item)}>{item}</button>)}
    </div>
    <div className="grid gap-4 md:grid-cols-2">{events.map((event) => <article key={event.id} className="card p-5"><div className="flex justify-between gap-3"><div><p className="text-xs uppercase tracking-wider text-brown/50">{event.category} · {event.priority}</p><h2 className="mt-2 font-semibold">{event.title}</h2><p className="mt-2 text-sm text-brown/60">{event.starts_at.slice(0, 10)} → {event.ends_at.slice(0, 10)}</p></div><span className={`rounded-full px-3 py-1 text-xs ${statusStyle(event.status)}`}>{event.status}</span></div><div className="mt-4 flex gap-2"><button className="btn-secondary" onClick={() => completeEvent(event)} disabled={event.status === "Completed"}>Complete</button><button className="rounded-xl p-2 hover:bg-cream" onClick={() => { setEditing(event); setShow(true); }}><Edit3 size={17}/></button><button className="rounded-xl p-2 text-red-700 hover:bg-red-50" onClick={() => removeEvent(event)}><Trash2 size={17}/></button></div></article>)}</div>
    {!events.length && <div className="card p-10 text-center text-brown/50">No events for this view</div>}
    {show && <Modal title={editing ? "Edit Event" : "Add Event"} close={() => { setShow(false); setEditing(null); }}><form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
      <label className="sm:col-span-2">Event name<input className="field mt-2" name="title" required defaultValue={editing?.title}/></label>
      <label>Category<select className="field mt-2" name="category" defaultValue={editing?.category || "Other"}>{categories.map((category) => <option key={category}>{category}</option>)}</select></label>
      <label>Priority<select className="field mt-2" name="priority" defaultValue={editing?.priority || "Medium"}>{priorities.map((priority) => <option key={priority}>{priority}</option>)}</select></label>
      <label>Start date<input className="field mt-2" name="start_date" type="date" required defaultValue={editing?.starts_at.slice(0, 10)}/></label>
      <label>Deadline<input className="field mt-2" name="deadline" type="date" defaultValue={editing?.ends_at.slice(0, 10)}/></label>
      <label>Related product<select className="field mt-2" name="related_product_id" defaultValue={editing?.related_product_id || ""}><option value="">None</option>{products.map((product) => <option key={product.id} value={product.id}>{product.name}</option>)}</select></label>
      <label>Related order<select className="field mt-2" name="related_order_id" defaultValue={editing?.related_order_id || ""}><option value="">None</option>{orders.map((order) => <option key={order.id} value={order.id}>{order.order_number} · {order.customer_name}</option>)}</select></label>
      <label>Status<select className="field mt-2" name="status" defaultValue={editing?.status || "Scheduled"}>{statuses.map((status) => <option key={status}>{status}</option>)}</select></label>
      <label className="sm:col-span-2">Description<textarea className="field mt-2" name="description" defaultValue={editing?.notes || ""}/></label>
      <div className="flex gap-3 sm:col-span-2"><button className="btn-primary flex-1">{editing ? "Save Changes" : "Save Event"}</button><button type="button" className="btn-secondary" onClick={() => { setShow(false); setEditing(null); }}>Cancel</button></div>
    </form></Modal>}
  </>;
}

function AnalyticsPage() {
  const [period, setPeriod] = useState("Current Month");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [report, setReport] = useState<any>(null);
  const load = () => {
    const params = new URLSearchParams({ period });
    if (period === "Custom Date Range" && start && end) {
      params.set("start", start); params.set("end", end);
    }
    api<any>(`/api/v1/analytics/summary?${params}`).then(setReport).catch(console.error);
  };
  useEffect(() => { load(); }, [period, start, end]);
  const periods = ["Current Month", "Previous Month", "Last 3 Months", "Last 6 Months", "Current Year", "All Time", "Custom Date Range"];
  const colors = ["#9CAA91", "#E9B8C1", "#D9C4A5", "#57483D", "#C7D2BE", "#E7C9A9"];
  return <>
    <PageHeader title="Analytics & Reports" subtitle="Date-range financial and operational reporting" action={<div className="flex gap-2"><button className="btn-secondary flex items-center gap-2" onClick={() => download("/api/v1/exports/csv?entity=sales", "sales.csv").catch(console.error)}><Download size={18}/>CSV</button><button className="btn-secondary flex items-center gap-2" onClick={() => download("/api/v1/exports/xlsx?entity=sales", "sales.xlsx").catch(console.error)}><Download size={18}/>Excel</button></div>} />
    <div className="card mb-5 flex flex-wrap gap-3 p-5">
      <select className="field w-auto" value={period} onChange={(e) => setPeriod(e.target.value)}>{periods.map((item) => <option key={item}>{item}</option>)}</select>
      {period === "Custom Date Range" && <><input className="field w-auto" type="date" value={start} onChange={(e) => setStart(e.target.value)}/><input className="field w-auto" type="date" value={end} onChange={(e) => setEnd(e.target.value)}/></>}
      {report && <span className="rounded-2xl bg-cream px-4 py-3 text-sm">{report.period}: {report.start_date} to {report.end_date}</span>}
    </div>
    {report && <>
      <div className="mb-5 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label="Revenue" value={formatMoney(report.metrics.revenue)} detail="Recognized at delivery" icon={TrendingUp}/>
        <StatCard label="Expenses" value={formatMoney(report.metrics.expenses)} detail="Manual + purchases" icon={ReceiptIndianRupee}/>
        <StatCard label="Net profit" value={formatMoney(report.metrics.net_profit)} detail="Revenue - expenses" icon={CircleDollarSign}/>
        <StatCard label="Investment" value={formatMoney(report.metrics.investment)} detail="Period investment" icon={CircleDollarSign}/>
        <StatCard label="Payments received" value={formatMoney(report.metrics.customer_payments_received)} detail="Actual cash collection" icon={ReceiptIndianRupee}/>
        <StatCard label="Outstanding" value={formatMoney(report.metrics.outstanding_balances)} detail="Customer balance" icon={ShoppingBag}/>
        <StatCard label="Orders received" value={String(report.metrics.orders_received)} detail="Within selected period" icon={PackageCheck}/>
        <StatCard label="Products sold" value={String(report.metrics.products_sold)} detail="Units on orders" icon={Flower2}/>
      </div>
      <div className="grid gap-5 lg:grid-cols-2">
        <section className="card p-6"><h2 className="mb-5 font-semibold">Revenue, expenses and profit trend</h2><div className="h-72"><ResponsiveContainer><BarChart data={report.revenue_trend.map((row: any, i: number) => ({ period: row.period, revenue: row.value, expenses: report.expense_trend[i]?.value || 0, profit: report.profit_trend[i]?.value || 0 }))}><CartesianGrid strokeDasharray="3 3"/><XAxis dataKey="period"/><YAxis/><Tooltip/><Legend/><Bar dataKey="revenue" fill="#9CAA91"/><Bar dataKey="expenses" fill="#E9B8C1"/><Bar dataKey="profit" fill="#D9C4A5"/></BarChart></ResponsiveContainer></div></section>
        <section className="card p-6"><h2 className="mb-5 font-semibold">Product sales</h2><div className="h-72"><ResponsiveContainer><BarChart data={report.product_sales}><XAxis dataKey="name"/><YAxis/><Tooltip/><Bar dataKey="value" fill="#9CAA91"/></BarChart></ResponsiveContainer></div></section>
        <section className="card p-6"><h2 className="mb-5 font-semibold">Expense categories</h2><div className="h-72"><ResponsiveContainer><PieChart><Pie data={report.expense_categories} dataKey="value" nameKey="name" outerRadius={100}>{report.expense_categories.map((_: any, i: number) => <Cell key={i} fill={colors[i % colors.length]}/>)}</Pie><Tooltip/><Legend/></PieChart></ResponsiveContainer></div></section>
        <section className="card p-6"><h2 className="mb-5 font-semibold">Order statuses</h2><div className="h-72"><ResponsiveContainer><PieChart><Pie data={report.order_statuses} dataKey="value" nameKey="name" outerRadius={100}>{report.order_statuses.map((_: any, i: number) => <Cell key={i} fill={colors[i % colors.length]}/>)}</Pie><Tooltip/><Legend/></PieChart></ResponsiveContainer></div></section>
      </div>
      <section className="card mt-5 p-6"><h2 className="mb-5 font-semibold">Production progress</h2><div className="h-72"><ResponsiveContainer><BarChart data={report.production_progress_chart}><XAxis dataKey="name"/><YAxis/><Tooltip/><Bar dataKey="value" fill="#E9B8C1"/></BarChart></ResponsiveContainer></div></section>
    </>}
  </>;
}

function SettingsPage() {
  const [message, setMessage] = useState("");
  async function backup() { await api("/api/v1/backups", { method: "POST" }); setMessage("Backup created successfully"); }
  async function reset() { if (window.confirm("Reset the database? A backup will be created first.")) { await api("/api/v1/database/reset?confirmation=RESET%20BLOOMCRAFT", { method: "POST" }); setMessage("Database reset complete"); } }
  return <><PageHeader title="Settings" subtitle="Account, backup, and database safeguards"/><div className="grid gap-5 lg:grid-cols-2"><section className="card p-6"><h2 className="font-semibold">Automatic backup</h2><p className="mt-2 text-sm text-brown/60">Create a timestamped SQLite backup before reset or export.</p><button className="btn-primary mt-5" onClick={backup}>Create backup now</button></section><section className="card p-6"><h2 className="font-semibold">Protected database reset</h2><p className="mt-2 text-sm text-brown/60">Creates a backup, then restores the initial 12 products and planned tasks.</p><button className="btn-secondary mt-5 text-red-700" onClick={reset}>Reset database</button></section></div>{message && <p className="mt-5 rounded-2xl bg-sage/20 p-4">{message}</p>}</>;
}

function Modal({ title, close, children }: { title: string; close: () => void; children: React.ReactNode }) {
  return <div className="fixed inset-0 z-50 grid place-items-center bg-brown/40 p-4"><section className="card max-h-[90vh] w-full max-w-2xl overflow-auto p-6"><div className="mb-5 flex items-center justify-between"><h2 className="text-xl font-semibold">{title}</h2><button onClick={close} aria-label="Close"><X/></button></div>{children}</section></div>;
}

function AppShell() {
  const [section, setSection] = useState<Section>("Dashboard");
  const [open, setOpen] = useState(false);
  const content = useMemo(() => {
    switch (section) {
      case "Dashboard": return <DashboardPage />;
      case "Products": return <ProductsPage />;
      case "Production": return <ProductionPage />;
      case "Inventory": return <InventoryPage />;
      case "Purchases": return <PurchasesPage />;
      case "Investment & Expenses": return <FinancePage />;
      case "Cost Calculator": return <CostCalculatorPage />;
      case "Orders": return <OrdersPage />;
      case "Calendar & Deadlines": return <CalendarPage />;
      case "Analytics & Reports": return <AnalyticsPage />;
      case "Settings": return <SettingsPage />;
      case "Sales": return <SalesPage />;
      default: return <DashboardPage />;
    }
  }, [section]);
  return <div className="min-h-screen bg-cream"><aside className={`fixed inset-y-0 left-0 z-40 w-72 bg-white p-5 shadow-soft transition md:translate-x-0 ${open ? "translate-x-0" : "-translate-x-full"}`}><div className="flex items-center gap-3 px-2"><div className="grid h-11 w-11 place-items-center rounded-2xl bg-pink/40"><Flower2/></div><div><p className="font-semibold">BloomCraft</p><p className="text-xs text-brown/50">Manager</p></div></div><nav className="mt-8 space-y-1">{navItems.map(([label, Icon]) => <button key={label} onClick={() => { setSection(label); setOpen(false); }} className={`flex w-full items-center gap-3 rounded-2xl px-4 py-3 text-left text-sm transition ${section === label ? "bg-brown text-white" : "hover:bg-cream"}`}><Icon size={18}/>{label}</button>)}</nav><button onClick={() => { logout().finally(() => window.location.reload()); }} className="mt-8 w-full rounded-2xl px-4 py-3 text-left text-sm text-red-700 hover:bg-red-50">Sign out</button></aside>{open && <div className="fixed inset-0 z-30 bg-brown/30 md:hidden" onClick={() => setOpen(false)}/>}<main className="md:ml-72"><header className="flex h-20 items-center justify-between px-5 md:px-8"><button className="md:hidden" onClick={() => setOpen(true)}><Menu/></button><p className="text-sm text-brown/50">Private business workspace</p><div className="h-10 w-10 rounded-full bg-pink/40"/></header><div className="p-5 md:p-8">{content}</div></main></div>;
}

export default function App() {
  const [authenticated, setAuthenticated] = useState(Boolean(getToken()));
  return authenticated ? <AppShell /> : <LoginPage onLogin={() => setAuthenticated(true)} />;
}
