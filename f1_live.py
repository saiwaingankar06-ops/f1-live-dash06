import fastf1
import pandas as pd
import json
import os
from datetime import datetime

CACHE_DIR = 'f1_cache'
os.makedirs(CACHE_DIR, exist_ok=True)
fastf1.Cache.enable_cache(CACHE_DIR)

def format_lap_time(seconds):
    if pd.isna(seconds) or seconds is None:
        return "--:--.---"
    try:
        total_ms = int(seconds * 1000)
        minutes = total_ms // 60000
        secs = (total_ms % 60000) / 1000
        return f"{minutes}:{secs:06.3f}"
    except:
        return "--:--.---"

def get_team_color(team):
    colors = {
        'Ferrari': '#E8002D',
        'Mercedes': '#27F4D2',
        'McLaren': '#FF8000',
        'Red Bull': '#3671C6',
        'Williams': '#64C4FF',
        'Haas': '#B6BABD',
        'Alpine': '#0093CC',
        'Kick Sauber': '#00877C',
        'Racing Bulls': '#6692FF',
        'Aston Martin': '#229971',
        'Cadillac': '#8A9099'
    }
    for name, color in colors.items():
        if name.lower() in team.lower():
            return color
    return '#888888'

def fetch_live_data():
    output = {
        "drivers": [],
        "constructors": [],
        "next_race": None,
        "lap_times": [],
        "speeds": []
    }

    try:
        year = 2026
        schedule = fastf1.get_schedule(year)

        now = datetime.now()

        for idx, row in schedule.iterrows():
            race_date = row['EventDate']
            if hasattr(race_date, 'date'):
                race_date = race_date.date()
            if race_date >= now.date():
                output['next_race'] = {
                    'Round': row['RoundNumber'],
                    'Country': row['Country'],
                    'Circuit': {'CircuitName': row['Location']},
                    'Date': str(race_date),
                    'EventName': row['EventName']
                }
                break

        current_event = None
        for idx, row in schedule.iterrows():
            race_date = row['EventDate']
            if hasattr(race_date, 'date'):
                race_date = race_date.date()
            if race_date <= now.date():
                current_event = row
            else:
                break

        if current_event is not None:
            country = current_event['Country']
            event_name = current_event['EventName']

            session_types = ['R', 'Q', 'FP3', 'FP2', 'FP1']
            for session_type in session_types:
                try:
                    session = fastf1.get_session(year, country, session_type)
                    session.load(laps=True, telemetry=True, weather=True, messages=True)

                    drivers = session.drivers
                    laps = session.laps

                    if len(laps) > 0:
                        driver_data = {}

                        for driver in drivers:
                            try:
                                driver_info = session.get_driver(driver)
                                name = driver_info['FullName']
                                code = driver_info['Abbreviation']
                                team = driver_info['TeamName']
                                color = get_team_color(team)

                                driver_laps = laps.pick_driver(driver)
                                if len(driver_laps) > 0:
                                    valid_laps = driver_laps[driver_laps['LapTime'].notna()]
                                    if len(valid_laps) > 0:
                                        best_lap = valid_laps.loc[valid_laps['LapTime'].idxmin()]
                                        lap_time = best_lap['LapTime'].total_seconds()
                                        lap_time_str = format_lap_time(lap_time)
                                    else:
                                        lap_time_str = "--:--.---"
                                else:
                                    lap_time_str = "--:--.---"

                                try:
                                    telemetry = session.telemetry
                                    driver_telemetry = telemetry[telemetry['Driver'] == driver]
                                    max_speed = driver_telemetry['Speed'].max()
                                    speed_str = str(int(max_speed)) if pd.notna(max_speed) else "---"
                                except:
                                    speed_str = "---"

                                driver_data[driver] = {
                                    'name': name,
                                    'code': code,
                                    'team': team,
                                    'color': color,
                                    'lap_time': lap_time_str,
                                    'speed': speed_str
                                }
                            except Exception as e:
                                print(f"Error processing driver {driver}: {e}")
                                continue

                        lap_times_list = sorted(
                            [d for d in driver_data.values() if d['lap_time'] != "--:--.---"],
                            key=lambda x: float(x['lap_time'].replace(':', '.').replace(',', '.')) if x['lap_time'] != "--:--.---" else float('inf')
                        )

                        speed_list = sorted(
                            [d for d in driver_data.values()],
                            key=lambda x: int(x['speed']) if x['speed'] != "---" else 0,
                            reverse=True
                        )

                        output['lap_times'] = lap_times_list
                        output['speeds'] = speed_list

                        drivers_sorted = sorted(driver_data.values(), key=lambda x: x['code'])
                        output['drivers'] = drivers_sorted

                        break

                except Exception as e:
                    print(f"Error loading {session_type} session: {e}")
                    continue

    except Exception as e:
        print(f"Error in fetch_live_data: {e}")
        import traceback
        traceback.print_exc()

    with open('f1_data.json', 'w', encoding='utf-8') as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    print(f"Data updated at {datetime.now()}")
    return output

def add_html_update_functions():
    html_update = '''
// Fetch and update lap times and speed data
async function fetchF1Data() {
    try {
        const response = await fetch('f1_data.json');
        const data = await response.json();

        if (data.lap_times && data.lap_times.length > 0) {
            updateLapTimes(data.lap_times);
        }
        if (data.speeds && data.speeds.length > 0) {
            updateSpeeds(data.speeds);
        }
    } catch (e) {
        console.log('Waiting for f1_data.json...');
    }
}

function updateLapTimes(drivers) {
    const container = document.getElementById('lapTimes');
    if (!container) return;
    container.innerHTML = '';

    drivers.slice(0, 10).forEach((d, i) => {
        const row = document.createElement('div');
        row.className = 'driver-row' + (i === 0 ? ' leader' : '');
        row.style = `--team-color: ${d.color || '#E8002D'}; opacity: 1; animation-delay: ${i * 0.1}s;`;
        row.innerHTML = `
            <div class="driver-pos">${String(i + 1).padStart(2, '0')}</div>
            <div class="driver-info">
                <div class="driver-line"><span class="driver-name">${d.name.split(' ').slice(-1)[0]}</span> <span class="driver-code" style="background:${d.color || '#E8002D'}">${d.code}</span></div>
                <div class="driver-team">${d.team}</div>
            </div>
            <div class="driver-pts-wrap"><div class="driver-pts">${d.lap_time}</div><div class="driver-pts-sub">LAP TIME</div></div>
        `;
        container.appendChild(row);
    });
}

function updateSpeeds(drivers) {
    const container = document.getElementById('speedData');
    if (!container) return;
    container.innerHTML = '';

    drivers.slice(0, 10).forEach((d, i) => {
        const row = document.createElement('div');
        row.className = 'driver-row';
        row.style = `--team-color: ${d.color || '#E8002D'}; opacity: 1; animation-delay: ${i * 0.1}s;`;
        row.innerHTML = `
            <div class="driver-pos">${String(i + 1).padStart(2, '0')}</div>
            <div class="driver-info">
                <div class="driver-line"><span class="driver-name">${d.name.split(' ').slice(-1)[0]}</span> <span class="driver-code" style="background:${d.color || '#E8002D'}">${d.code}</span></div>
                <div class="driver-team">${d.team}</div>
            </div>
            <div class="driver-pts-wrap"><div class="driver-pts">${d.speed}</div><div class="driver-pts-sub">KM/H</div></div>
        `;
        container.appendChild(row);
    });
}

// Fetch data on load and every 30 seconds
fetchF1Data();
setInterval(fetchF1Data, 30000);
'''
    return html_update

if __name__ == "__main__":
    print("Fetching F1 live data...")
    fetch_live_data()
    print("\nHTML update code to add to your index.html (before </body>):\n")
    print(add_html_update_functions())
    print("\nRun this script with: python f1_live.py")
    print("Then schedule it to run manually before viewing your HTML.")

from flask import Flask, send_file, jsonify
import threading
import time

app = Flask(__name__)

@app.route('/')
def index():
    return send_file('index.html')

@app.route('/f1_data.json')
def data():
    return send_file('f1_data.json')

def schedule_fetch():
    while True:
        fetch_live_data()
        time.sleep(30)

if __name__ == "__main__":
    port = int(os.environ.get('PORT', 8080))
    fetch_live_data()
    threading.Thread(target=schedule_fetch, daemon=True).start()
    app.run(host='0.0.0.0', port=port)
