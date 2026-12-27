import { useEffect, useState, FormEvent } from "react";
import { createRoot } from "react-dom/client";
import {
  Sparkles,
  ShoppingBag,
  ArrowRight,
  MapPin,
  Plus,
  Minus,
  Utensils,
  LogOut,
  Trash2,
} from "lucide-react";
import "./style.css";
type Dish = {
  dish_id: string;
  name: string;
  quantity: number;
  price: number;
  diet: string;
  allergens: string[];
  eta: number;
  spice: number;
};
type Row = {
  restaurant_id: string;
  name: string;
  cuisine: string;
  open: boolean;
  rating: number;
  dishes: Dish[];
};
type Basket = {
  items: Dish[];
  total: number;
  fee: number;
  eta: number;
  confirmation_id?: string;
  challenge?: string;
  address?: string;
};
type Order = Basket & { order_id: string; status: string };
type Msg = { who: string; message: string; data?: Dish[] };
type Profile = {
  city: string;
  diet: string;
  address: string;
  allergens: string[];
  budget: number | null;
  lat?: number;
  lng?: number;
};
const blank: Basket = { items: [], total: 0, fee: 0, eta: 0 };
function App() {
  const [picks, setPicks] = useState<
    (Dish & { reason: string; restaurant: string })[]
  >([]);
  const speech =
    (window as any).SpeechRecognition ||
    (window as any).webkitSpeechRecognition;
  function listen() {
    const mic = new speech();
    mic.lang = "en-IN";
    mic.onresult = (event: any) => say(event.results[0][0].transcript);
    mic.onerror = () => notice("Voice unavailable. Please type your request.");
    mic.start();
  }
  const [token, setToken] = useState(""),
    [page, go] = useState("Welcome"),
    [p, profile] = useState<Profile>({
      city: "Bengaluru",
      address: "",
      allergens: [],
      diet: "veg",
      budget: null,
    }),
    [rows, list] = useState<Row[]>([]),
    [cart, setCart] = useState(blank),
    [preview, quote] = useState<Basket>(),
    [history, orders] = useState<Order[]>([]),
    [messages, chat] = useState<Msg[]>([]),
    [query, search] = useState(""),
    [swap, replace] = useState(""),
    [text, say] = useState(""),
    [busy, loading] = useState(false),
    [error, notice] = useState(""),
    [trace, step] = useState(""),
    [password, approve] = useState("");
  async function api(
    path: string,
    body?: unknown,
    method = body ? "POST" : "GET",
    signal?: AbortSignal,
  ) {
    const r = await fetch("/api/" + path, {
      method,
      headers: {
        "Content-Type": "application/json",
        Authorization: "Bearer " + token,
      },
      body: body ? JSON.stringify(body) : undefined,
      signal,
    });
    if (r.ok && r.headers.get("content-type")?.includes("event-stream")) return r;
    if (r.status === 204) return;
    const fallback = r.ok
      ? "The server returned an invalid response. Please try again."
      : "Request failed (HTTP " + r.status + "). Please try again.";
    let data;
    try {
      data = await r.json();
    } catch (error) {
      if (signal?.aborted) throw error;
      if (!r.ok && r.status >= 500 && r.headers.get("content-type")?.includes("text/plain"))
        throw Error("Server or proxy error (HTTP " + r.status + "). Please try again.");
      throw Error(fallback);
    }
    if (!r.ok) {
      const detail = data?.detail;
      throw Error(typeof detail === "string" ? detail : detail?.[0]?.msg || fallback);
    }
    if (data == null) throw Error(fallback);
    return data;
  }
  async function stream(r: Response, cb: (e: any) => void) {
    const reader = r.body!.pipeThrough(new TextDecoderStream()).getReader();
    let buf = "";
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += value;
      const events = buf.split("\n\n");
      buf = events.pop()!;
      events.forEach((line) => {
        if (line.startsWith("data: ")) cb(JSON.parse(line.slice(6)));
      });
    }
  }
  async function work(f: () => Promise<void>) {
    if (busy) return;
    loading(true);
    notice("");
    try {
      await f();
    } catch (e) {
      notice((e as Error).message);
    } finally {
      loading(false);
      step("");
    }
  }
  async function refresh() {
    const [a, b] = await Promise.all([api("cart"), api("orders")]);
    setCart(a);
    orders(b);
  }
  async function browse(q = "") {
    setPicks(q ? [] : await api("picks"));
    list((await api("search", { query: q, open_only: false })).restaurants);
  }
  useEffect(() => {
    if (token)
      work(async () => {
        profile(await api("profile"));
        await refresh();
        await browse();
        chat(await api("messages"));
      });
  }, [token]);
  const ids = history
    .filter((o) => !["DELIVERED", "CANCELLED"].includes(o.status))
    .map((o) => o.order_id)
    .join(",");
  useEffect(() => {
    if (!ids || !token) return;
    const controller = new AbortController();
    ids.split(",").forEach((id) =>
      api("orders/" + id + "/stream", undefined, "GET", controller.signal)
        .then((r) =>
          stream(r, (e) =>
            orders((old) => old.map((o) => (o.order_id === id ? e.order : o))),
          ),
        )
        .catch(() => {
          if (!controller.signal.aborted)
            notice("Tracking paused. Refresh orders.");
        }),
    );
    return () => controller.abort();
  }, [ids, token]);
  function login(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = Object.fromEntries(new FormData(e.currentTarget));
    work(async () => {
      if (token) {
        await api("profile", p, "PUT");
        quote(undefined);
        await browse();
      } else {
        const a = await api(
          page === "Login" ? "login" : "signup",
          page === "Login" ? f : { ...f, profile: p },
        );
        setToken(a.token);
      }
      go("Discover");
    });
  }
  function edit(d: Dish, operation = "add", quantity = 1) {
    work(async () => {
      const next = await api("cart", {
        dish_id: d.dish_id,
        operation: swap && operation === "add" ? "replace" : operation,
        quantity,
        replace_id: swap || null,
      });
      setCart(next);
      quote(undefined);
      replace("");
    });
  }
  function ask(t: string) {
    if (!t.trim()) return;
    work(async () => {
      say("");
      quote(undefined);
      chat((a) => [...a, { who: "user", message: t }]);
      await stream(await api("chat/stream", { text: t }), (e) => {
        if (e.tool) step(e.tool.replaceAll("_", " "));
        if (e.error) notice(e.error);
        if (e.result) {
          const r = e.result;
          chat((a) => [
            ...a,
            {
              who: "assistant",
              message: r.message,
              data: Array.isArray(r.data) ? r.data : undefined,
            },
          ]);
          if (r.data?.confirmation_id) quote(r.data);
        }
      });
      await refresh();
    });
  }
  function dish(d: Dish, open = true) {
    return (
      <article key={d.dish_id}>
        <div>
          <b>{d.name}</b>
          <small>
            {d.diet} · spice {d.spice}/5 · {d.eta} min
          </small>
          <small>{d.allergens?.join(", ") || "No listed allergens"}</small>
        </div>
        <button
          disabled={!open || busy}
          aria-label={"Add " + d.name}
          onClick={() => edit(d)}
        >
          ₹{d.price}
          <Plus size={15} />
        </button>
      </article>
    );
  }
  const form = (
    <form onSubmit={login} className="panel form">
      <h2>{page}</h2>
      {!token && (
        <>
          <label>
            Email
            <input name="email" type="email" required />
          </label>
          <label>
            Password
            <input
              name="password"
              type="password"
              minLength={10}
              placeholder="10 characters minimum"
              required
            />
          </label>
        </>
      )}
      {page !== "Login" && (
        <>
          <label>
            Delivery city
            <select
              value={p.city}
              onChange={(e) => profile({ ...p, city: e.target.value })}
            >
              {[
                "Bengaluru",
                "Delhi",
                "Mumbai",
                "Pune",
                "Hyderabad",
                "Chennai",
              ].map((v) => (
                <option key={v}>{v}</option>
              ))}
            </select>
          </label>
          <label>
            Address
            <input
              required
              value={p.address}
              onChange={(e) => profile({ ...p, address: e.target.value })}
            />
          </label>
          <label>
            Diet
            <select
              value={p.diet}
              onChange={(e) => profile({ ...p, diet: e.target.value })}
            >
              {["veg", "jain", "eggetarian", "nonveg"].map((v) => (
                <option key={v}>{v}</option>
              ))}
            </select>
          </label>
          <label>
            Allergens, comma separated
            <input
              defaultValue={p.allergens.join(", ")}
              onChange={(e) =>
                profile({
                  ...p,
                  allergens: e.target.value
                    .split(",")
                    .map((a) => a.trim())
                    .filter(Boolean),
                })
              }
            />
          </label>
          <label>
            Budget including delivery (₹)
            <input
              type="number"
              min="1"
              value={p.budget || ""}
              onChange={(e) =>
                profile({ ...p, budget: Number(e.target.value) || null })
              }
            />
          </label>
        </>
      )}
      <button className="primary" disabled={busy}>
        {token ? "Save settings" : "Continue"} <ArrowRight />
      </button>
    </form>
  );
  return (
    <>
      <header>
        <div className="brand">
          <Utensils />
          twiggy<span>genie</span>
        </div>
        {token ? (
          <>
            <small>
              <MapPin size={16} />
              {p.city}
            </small>
            <nav>
              {["Discover", "Genie", "Orders", "Profile"].map((x) => (
                <button
                  key={x}
                  aria-pressed={page === x}
                  onClick={() => {
                    go(x);
                    if (x === "Orders") work(refresh);
                  }}
                >
                  {x}
                </button>
              ))}
            </nav>
            <a href="#bag" aria-label="Cart">
              <ShoppingBag />
              {cart.items.length}
            </a>
            <button
              aria-label="Logout"
              onClick={() =>
                work(async () => {
                  await api("logout", {});
                  location.reload();
                })
              }
            >
              <LogOut />
            </button>
          </>
        ) : (
          <nav>
            <button onClick={() => go("Login")}>Login</button>
            <button className="primary" onClick={() => go("Sign up")}>
              Sign up
            </button>
          </nav>
        )}
      </header>
      {error && <p role="alert">{error}</p>}
      {busy && <div role="status">{trace || "Working…"}</div>}
      {!token ? (
        page === "Welcome" ? (
          <section className="hero">
            <div>
              <strong>FOOD DELIVERY · SIX CITIES</strong>
              <h1>
                What are you
                <br />
                craving<span> today?</span>
              </h1>
              <p>
                Find dishes that fit your diet, budget and delivery time. Review
                every order before it leaves your cart.
              </p>
              <button className="primary" onClick={() => go("Sign up")}>
                Get started <ArrowRight />
              </button>
            </div>
            <div className="plate" aria-hidden="true">
              🍛
            </div>
          </section>
        ) : (
          form
        )
      ) : (
        <main>
          <section>
            {page === "Profile" ? (
              form
            ) : page === "Discover" ? (
              <>
                <h2>Explore {p.city}</h2>
                {!swap &&
                  !query &&
                  picks.map((d) => (
                    <div className="panel" key={d.dish_id}>
                      <strong>
                        {d.reason} ? {d.restaurant}
                      </strong>
                      {dish(d)}
                    </div>
                  ))}
                <form
                  className="bar"
                  onSubmit={(e) => {
                    e.preventDefault();
                    work(() => browse(query));
                  }}
                >
                  <input
                    aria-label="Search"
                    placeholder="Dish, restaurant or cuisine"
                    value={query}
                    onChange={(e) => search(e.target.value)}
                  />
                  <button className="primary">Search</button>
                </form>
                {swap && (
                  <button onClick={() => replace("")}>
                    Pick a replacement · Cancel
                  </button>
                )}
                {!rows.length && !busy && <p>No matching dishes.</p>}
                {rows.map((r) => (
                  <details className="panel" key={r.restaurant_id}>
                    <summary>
                      <b>{r.name}</b> · ★ {r.rating}
                      <small>
                        {r.cuisine} · {r.open ? "Open" : "Closed"} ·{" "}
                        {r.dishes.length} dishes
                      </small>
                    </summary>
                    {r.dishes.map((d) => dish(d, r.open))}
                  </details>
                ))}
              </>
            ) : page === "Genie" ? (
              <>
                <h2>
                  <Sparkles /> Ask Genie
                </h2>
                {["Spicy under ₹400", "Find a dosa", "Preview my cart"].map(
                  (t) => (
                    <button key={t} onClick={() => ask(t)}>
                      {t}
                    </button>
                  ),
                )}
                {messages.map((m, i) => (
                  <div key={i} className={"panel " + m.who}>
                    {m.message}{" "}
                    {m.who === "assistant" && "speechSynthesis" in window && (
                      <button
                        aria-label="Read aloud"
                        onClick={() =>
                          speechSynthesis.speak(
                            new SpeechSynthesisUtterance(m.message),
                          )
                        }
                      >
                        Listen
                      </button>
                    )}
                    {m.data?.map((d) => dish(d))}
                  </div>
                ))}
                <form
                  className="bar"
                  onSubmit={(e) => {
                    e.preventDefault();
                    ask(text);
                  }}
                >
                  <input
                    aria-label="Message"
                    value={text}
                    onChange={(e) => say(e.target.value)}
                    placeholder="What sounds good?"
                  />
                  {speech&&<button type="button" title="Your browser may process audio remotely" onClick={listen}>Dictate</button>}
<button className="primary" disabled={busy}>
                    Send
                  </button>
                </form>
              </>
            ) : (
              <>
                <h2>Orders</h2>
                <p>Simulated tracking · Updates automatically</p>
                {!history.length && <p>No orders yet.</p>}
                {history.map((o) => (
                  <div key={o.order_id} className="panel">
                    <b>{o.status.replaceAll("_", " ")}</b> · ₹{o.total}
                    <p>
                      {o.items
                        .map((d) => d.quantity + " × " + d.name)
                        .join(", ")}
                    </p>
                    {["PLACED", "ACCEPTED"].includes(o.status) && (
                      <button
                        onClick={() =>
                          work(async () => {
                            await api("orders/" + o.order_id + "/cancel", {});
                            await refresh();
                          })
                        }
                      >
                        Cancel order
                      </button>
                    )}
                  </div>
                ))}
              </>
            )}
          </section>
          <aside id="bag" className="panel">
            <h2>
              <ShoppingBag /> Your cart
            </h2>
            {!cart.items.length ? (
              <p>Choose a dish to get started.</p>
            ) : (
              <>
                {cart.items.map((d) => (
                  <div key={d.dish_id}>
                    <b>
                      {d.name} · ₹{d.price * d.quantity}
                    </b>
                    <article>
                      <button
                        aria-label="Decrease"
                        disabled={d.quantity === 1}
                        onClick={() => edit(d, "set", d.quantity - 1)}
                      >
                        <Minus />
                      </button>
                      {d.quantity}
                      <button
                        aria-label="Increase"
                        onClick={() => edit(d, "set", d.quantity + 1)}
                      >
                        <Plus />
                      </button>
                      <button
                        onClick={() => {
                          replace(d.dish_id);
                          go("Discover");
                        }}
                      >
                        Swap
                      </button>
                      <button
                        aria-label="Remove"
                        onClick={() => edit(d, "remove")}
                      >
                        <Trash2 />
                      </button>
                    </article>
                  </div>
                ))}
                <p>
                  Delivery ₹{cart.fee} · {cart.eta} min
                </p>
                <h3>Total ₹{cart.total}</h3>
                {preview ? (
                  <>
                    <p>
                      Deliver to {preview.address} · ₹{preview.total}
                    </p>
                    {preview.challenge && (
                      <label>
                        Approve with password
                        <input
                          type="password"
                          value={password}
                          onChange={(e) => approve(e.target.value)}
                        />
                      </label>
                    )}
                    <button
                      className="primary"
                      disabled={busy}
                      onClick={() =>
                        work(async () => {
                          if (preview.challenge) {
                            await api("approve", {
                              challenge: preview.challenge,
                              password,
                            });
                            approve("");
                          }
                          await api("orders", { cid: preview.confirmation_id });
                          quote(undefined);
                          await refresh();
                          go("Orders");
                        })
                      }
                    >
                      Confirm order
                    </button>
                    <button onClick={() => quote(undefined)}>Back</button>
                  </>
                ) : (
                  <button
                    className="primary"
                    disabled={busy}
                    onClick={() =>
                      work(async () => quote(await api("preview", {})))
                    }
                  >
                    Review order
                  </button>
                )}
              </>
            )}
            <small>
              Menu labels cannot guarantee absence of cross-contact.
            </small>
          </aside>
        </main>
      )}
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
