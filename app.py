"""EcobiciMonitor dashboard: which stations need rebalancing, and when.

Replays October and November 2026, two months the model never saw in training.
"""
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

DATA = Path(__file__).parent / "data"
BLUE, ORANGE, RED, GRAY = "#257de0", "#f47230", "#dc3c3d", "#9a9a9a"
WINDOWS = {"Morning (7-10 h)": (7, 9), "Evening (17-20 h)": (17, 19)}

st.set_page_config(page_title="EcobiciMonitor", page_icon="🚲", layout="wide")


@st.cache_data
def load():
    trips = pd.read_parquet(DATA / "predicciones.parquet")
    stations = pd.read_parquet(DATA / "estaciones.parquet").set_index("estacion")
    trips["estacion"] = trips["estacion"].astype(str)
    trips["date"] = trips["hora"].dt.normalize()
    trips["h"] = trips["hora"].dt.hour
    return trips, stations


@st.cache_data
def daily_balance(date, window):
    """Net bikes (arrivals - departures) per station for one day and time window."""
    trips, stations = load()
    first, last = WINDOWS[window]
    d = trips[(trips["date"] == date) & trips["h"].between(first, last)]
    g = d.groupby("estacion")[["retiros", "arribos", "retiros_modelo", "arribos_modelo"]].sum()
    out = pd.DataFrame({
        "predicted": g["arribos_modelo"] - g["retiros_modelo"],
        "actual": g["arribos"] - g["retiros"],
    })
    return out.join(stations, how="inner")


trips, stations = load()

st.title("🚲 EcobiciMonitor")
st.markdown(
    "Which Ecobici stations in Mexico City should be rebalanced first? "
    "Each forecast uses only data available at midnight, before the day starts. "
    "Pick a day to compare it with what happened."
)

c1, c2, c3, c4 = st.columns(4)
first_day, last_day = trips["date"].min().date(), trips["date"].max().date()
default_day = pd.Timestamp("2026-11-10").date()
day = c1.date_input("Day", min(max(default_day, first_day), last_day), min_value=first_day, max_value=last_day)
window = c2.selectbox("Time window", list(WINDOWS))
action = c3.selectbox("Action", ["Bring bikes", "Remove bikes"],
                      help="Bring bikes where more leave than arrive. Remove bikes where more arrive than leave.")
n = c4.slider("Stations to visit", 5, 50, 20, step=5)

sign = -1 if action == "Bring bikes" else 1
table = daily_balance(pd.Timestamp(day), window)
table["need"] = (sign * table["predicted"]).clip(lower=0)
table["real_need"] = (sign * table["actual"]).clip(lower=0)
chosen = table.nlargest(n, "need")
worst = table.nlargest(n, "real_need")

covered = chosen["real_need"].sum() / worst["real_need"].sum() if worst["real_need"].sum() else 0
k1, k2, k3 = st.columns(3)
k1.metric("Predicted imbalance at these stations", f"{chosen['need'].sum():,.0f} bikes")
k2.metric("Imbalance that actually occurred there", f"{chosen['real_need'].sum():,.0f} bikes")
k3.metric("Coverage", f"{covered:.0%}",
          help=f"Actual imbalance at the {n} chosen stations, compared with the {n} that turned out worst. "
               "100% is a perfect list.")

left, right = st.columns([3, 2])
with left:
    st.subheader("Where to go")
    rest = table.drop(chosen.index)
    color = RED if sign < 0 else BLUE
    fig = go.Figure()
    for data, name, c, size in [
        (rest, "Other stations", GRAY, 6),
        (chosen, action, color, 10 + 22 * (chosen["need"] / max(chosen["need"].max(), 1)) ** 0.5),
    ]:
        fig.add_trace(go.Scattermap(
            lat=data["lat"], lon=data["lon"], name=name,
            marker=dict(color=c, size=size, opacity=0.85),
            customdata=data[["name", "predicted", "actual", "capacity"]],
            hovertemplate="<b>%{customdata[0]}</b><br>Predicted net: %{customdata[1]:+.0f}"
                          "<br>Actual net: %{customdata[2]:+.0f}<br>Docks: %{customdata[3]:.0f}<extra></extra>",
        ))
    fig.update_layout(
        map=dict(style="open-street-map", zoom=11.3,
                 center=dict(lat=float(table["lat"].mean()), lon=float(table["lon"].mean()))),
        height=560, margin=dict(l=0, r=0, t=0, b=0),
        legend=dict(x=0.01, y=0.99, bgcolor="rgba(255,255,255,0.85)", font=dict(color="#191919")),
    )
    st.plotly_chart(fig, width="stretch")

with right:
    st.subheader("Priority list")
    view = chosen.reset_index()[["name", "capacity", "need", "real_need"]].copy()
    view.index = range(1, len(view) + 1)
    view[["need", "real_need"]] = view[["need", "real_need"]].round().astype(int)
    st.dataframe(view, height=560, width="stretch", column_config={
        "name": "Station", "capacity": "Docks", "need": "Predicted", "real_need": "Actual"})

st.subheader("One station, hour by hour")
order = table.sort_values("need", ascending=False).index.tolist()
station = st.selectbox("Station", order, format_func=lambda s: stations.loc[s, "name"])
s = trips[(trips["estacion"] == station) & (trips["date"] == pd.Timestamp(day)) & (trips["h"] >= 5)].sort_values("h")
for col, field, title in zip(st.columns(2), ["retiros", "arribos"], ["Departures per hour", "Arrivals per hour"]):
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=s["h"], y=s[field], name="Actual", line=dict(color=ORANGE, width=2)))
    fig.add_trace(go.Scatter(x=s["h"], y=s[f"{field}_modelo"], name="Predicted", line=dict(color=BLUE, width=2)))
    top = max(s[["retiros", "arribos", "retiros_modelo", "arribos_modelo"]].max().max() * 1.1, 1)
    fig.update_layout(title=title, height=320, margin=dict(l=0, r=0, t=70, b=0), hovermode="x unified",
                      legend=dict(orientation="h", y=1.12, x=0),
                      xaxis=dict(dtick=3, ticksuffix=" h"), yaxis=dict(range=[0, top]))
    fig.update_yaxes(hoverformat=".1f")
    col.plotly_chart(fig, width="stretch")

with st.expander("Method and limitations"):
    st.markdown("""
- **Model:** two LightGBM models (departures and arrivals) trained on January to August 2026.
- **Result:** 9% lower error than a 4-week average. For choosing 20 stations each working morning,
  it covered 91% of the worst shortages, against 89% for that average.
- **Unmet demand is invisible:** nobody can take a bike from an empty station, so real need may be higher.
- **Truck movements are not in the data.** Imbalance means arrivals minus departures, not bikes parked.
- **This is a replay of past days,** not a live forecast.

Data: [Ecobici open data](https://ecobici.cdmx.gob.mx/datos-abiertos/).
Code: [GitHub](https://github.com/MauricioAcosta2004/EcobiciMonitor).
Independent project, not affiliated with Ecobici.
""")
