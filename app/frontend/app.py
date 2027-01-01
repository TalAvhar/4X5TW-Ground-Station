from datetime import datetime
from flask import Flask, render_template, request, jsonify

from app.backend.config import get_config
from app.backend.database import DatabaseUtils

add_command = DatabaseUtils.add_command

# Set by startup.py via attach_runtime(); None when the UI runs standalone.
_hardware = None
_scheduler = None


def attach_runtime(hardware, scheduler):
    global _hardware, _scheduler
    _hardware, _scheduler = hardware, scheduler


app = Flask(__name__)

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/satellite")
def satellite():
    return render_template("satellite.html")

@app.route("/tco-recieve")
def tcoreceieve():
    return render_template("tco-recieve.html")

@app.route("/tco-summary")
def tcosummary():
    return render_template("tco-summary.html")

@app.route("/tco-time")
def time():
    return render_template("tco-time.html")

@app.route("/tco-transmit")
def tcotransmit():
    return render_template("tco-transmit.html")


@app.route("/api/status")
def api_status():
    def log_entry(row):
        _, timestamp, source, level, message = row
        return {"timestamp": timestamp, "source": source, "level": level, "message": message}

    return jsonify({
        "hardware": _hardware.status() if _hardware else None,
        "schedule": _scheduler.status() if _scheduler else None,
        "alerts": [log_entry(r) for r in DatabaseUtils.fetch_recent_logs(("ALERT",), 20)],
        "recent_logs": [log_entry(r) for r in DatabaseUtils.fetch_recent_logs(limit=30)],
    })


@app.route('/submit-command', methods=['POST'])
def submit_command():
    data = clean_empty_fields(request.get_json())
    print(f"Received command: {data}")
    process_received_command(data)
    return "Command added."


def process_received_command(data):
    satellite = data['satellite']

    # Determine time mode and pass count
    if data['time']['followingPasses']:
        time_mode = "passes"
        pass_count = int(data['time']['followingPasses'])
        start_time = None
        end_time = None
    else:
        time_mode = "manual"
        pass_count = None
        start_time = None
        end_time = None

    # Determine if transmission exists
    is_transmit = 1 if data['transmit']['name'] else 0

    # Always receiving
    is_receive = 1

    # Build transmit parameters
    transmit = data['transmit']
    transmit_params = [
        transmit['num01'],
        transmit['num02'],
        transmit['dropdown01'],
        transmit['dropdown02'],
        parse_datetime_string(transmit['startTime']) if transmit['startTime'] else None,
        parse_datetime_string(transmit['endTime']) if transmit['endTime'] else None
    ]

    # Build receive parameters
    rec = data['recieve']
    receive_params = [
        rec['dongle'],
        rec['modulation'],
        int(rec['frequency']) if rec['frequency'] else None,
        float(rec['sampleRate']) if 'sampleRate' in rec and rec['sampleRate'] else 1.5,
        int(rec['gain']) if rec['gain'] else 0,
        int(rec['freqCorrection']) if rec['freqCorrection'] else 0,
        int(rec['bandwidth']) if rec['bandwidth'] else 20000,
        int(rec['baudRate']) if rec['baudRate'] else 9600,
        int(rec['audioRate']) if rec['audioRate'] else 48000,
        int(rec['afCarrier']) if rec['afCarrier'] else 1700,
        int(rec['channelRate']) if rec['channelRate'] else 0,
        int(rec['decimationFactor']) if rec['decimationFactor'] else 10,
        int(rec['deviation']) if rec['deviation'] else 400,
        int(rec['fskDeviation']) if rec['fskDeviation'] else 4800,
        1 if str(rec['isModulation']).lower() == "true" else 0,
        int(rec['taps']) if rec['taps'] else 1,
        1800  # 30 minutes default duration
    ]

    # Actually insert into DB
    add_command(
        satellite=satellite,
        time_mode=time_mode,
        pass_count=pass_count,
        start_time=start_time,
        end_time=end_time,
        is_transmit=is_transmit,
        is_receive=is_receive,
        transmit_params=transmit_params,
        receive_params=receive_params
    )

def clean_empty_fields(obj):
    if isinstance(obj, dict):
        return {k: clean_empty_fields(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [clean_empty_fields(v) for v in obj]
    elif obj in ("", [], {}):
        return None
    else:
        return obj


def parse_datetime_string(datetime_string):
    if not datetime_string:
        return None
    dt = datetime.fromisoformat(datetime_string)
    return [dt.day, dt.month, dt.year, dt.hour, dt.minute, dt.second]



def run_web_server():
    web = get_config().web
    # The reloader would re-execute startup.py in a child process, so it stays off.
    app.run(host=web.host, port=web.port, debug=web.debug, use_reloader=False)


# Standalone (UI only, no scheduler): python -m app.frontend.app
if __name__ == "__main__":
    DatabaseUtils.init_db()
    run_web_server()
