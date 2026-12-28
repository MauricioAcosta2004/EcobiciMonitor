# EcobiciMonitor

**Where and when does Mexico City's bike share run out of bikes, and which stations should be rebalanced first?**

Analysis of 18.3 million Ecobici trips (December 2025 to November 2026) using Python, SQL and BigQuery.

### [Open the live dashboard](https://ecobicimonitor.streamlit.app/)

If the app is asleep, press the button on screen and wait a moment for it to wake up.

## Key findings

### 1. Buenavista needs bikes in the morning and empty docks in the evening

Five stations next to the Buenavista transit hub have 327 docks combined. On an average working day, 513 more bikes leave than arrive between 5 a.m. and 2 p.m. Even if every dock started full, **at least 186 bikes would have to be brought in** to serve the trips that took place.

The flow then reverses: from 2 p.m. to midnight, about 970 more bikes arrive than leave.

![Cumulative arrivals minus departures at Buenavista](figures/02_buenavista.png)

### 2. Bikes move from the edges of the network to the office corridors

Between 7 and 10 a.m. on working days, 409 of 677 stations lose bikes. Bikes accumulate in Polanco, along Paseo de la Reforma and along Insurgentes. The station at Reforma - Río de la Plata gains about 100 bikes per morning with only 39 docks.

![Map of morning bike balance by station](figures/03_mapa_manana.png)

*Red: more departures than arrivals. Blue: more arrivals than departures.*

### 3. A few stations account for much of the problem

The 20 stations with the largest morning deficit (3% of the network) account for 25% of the total deficit, and the top 50 account for 39%. This makes a short priority list a reasonable starting point for rebalancing.

### 4. Working days follow the commute

Working days peak at 8 a.m. and 6 p.m., with 4,912 trips in the 6 p.m. hour. Weekends and holidays have a single peak at 1 p.m., with 3,121 trips.

![Average trips by hour](figures/01_perfil_horario.png)

## Can we forecast it?

Two LightGBM models predict departures and arrivals per station and hour for the next day, using only data available at midnight. They were trained on January to August 2026, tuned on September and tested on October and November.

| Method | Error, departures (MAE) | Error, arrivals (MAE) | Morning deficit covered* |
|---|---|---|---|
| Same hour last week | 2.35 | 2.22 | 83.9% |
| 4-week average | 1.93 | 1.82 | 89.4% |
| **LightGBM** | **1.76** | **1.66** | **91.3%** |

*\*Each of the 42 working days in the test period, every method picks 20 stations. This is the actual deficit at those stations, relative to the 20 that turned out worst.*

**The model reduces error by 9% against the 4-week average, but it barely changes which stations to visit.** Morning deficits are very regular, so I would start with the simple average and use the model when the number of bikes matters. The model also tends to underestimate the sharpest peaks, as the Buenavista example shows.

![Actual and predicted departures at Buenavista](figures/05_prediccion_buenavista.png)

## How it works

1. **Ingestion** ([`01_ingesta_ecobici.ipynb`](01_ingesta_ecobici.ipynb)): downloads 12 monthly CSV files, standardizes column names and dates, and loads them into BigQuery.
2. **Cleaning:** removes trips longer than 3 hours or started before December 2025 (8,357 trips, 0.05%). Implausible ages are set to null, but the trip is kept because the bike still moved.
3. **Demand table and analysis** ([`02_demanda_y_analisis.ipynb`](02_demanda_y_analisis.ipynb)): builds a table of 5.9 million rows, one per station and hour, including hours with no trips. An automatic check confirms that no trips are lost or duplicated.

4. **Forecasting** ([`03_prediccion_demanda.ipynb`](03_prediccion_demanda.ipynb)): builds lag features in SQL, trains the models and compares them with two simple rules.
5. **Dashboard** ([live app](https://ecobicimonitor.streamlit.app/), [`app.py`](app.py)): a Streamlit app that replays October and November 2026. [`04_exportar_dashboard.ipynb`](04_exportar_dashboard.ipynb) exports its data, so it does not depend on BigQuery.

The notebooks and chart labels are in Spanish.

## Limitations

- **Unmet demand is invisible.** Nobody can take a bike from an empty station, so real demand may be higher than recorded trips.
- **Truck movements are not in the data.** The need for rebalancing is inferred from trips and dock capacity.
- **Capacity is a current snapshot.** It comes from the live feed and may have changed during the year.
- **Station closures are not identified.** Hours when a station was out of service count as zero demand, which can lower its averages.

## Run it yourself

1. Create a Google Cloud project and use the [BigQuery sandbox](https://cloud.google.com/bigquery/docs/sandbox), which is free and needs no credit card.
2. Open the notebooks in Google Colab and set `PROJECT_ID` to your own project.
3. Run them in order.

Sandbox tables expire after 60 days. Run the notebooks again to recreate them.

To run only the dashboard: `pip install -r requirements.txt` and then `streamlit run app.py`.

## Next steps

- [ ] Add weather data to the model
- [ ] Test whether the gain over the 4-week average is statistically reliable
- [ ] Collect the live station feed to measure how long stations stay empty

## Data

[Ecobici open data](https://ecobici.cdmx.gob.mx/datos-abiertos/) (trip history and live station feed). This is an independent project, not affiliated with Ecobici.
