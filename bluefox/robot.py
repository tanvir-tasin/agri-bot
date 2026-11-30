import time
import io
import os
import serial
import numpy as np
import threading
import cv2 
from datetime import datetime
from flask import Flask, render_template_string, Response, request, jsonify, render_template
from flask_socketio import SocketIO
from picamera2 import Picamera2 
from PIL import Image

# --- ১. AI লাইব্রেরি সেটআপ ---
try:
    import tflite_runtime.interpreter as tflite
except ImportError:
    try:
        import tensorflow.lite as tflite
    except:
        print("⚠️ AI Library Not Found!")
        tflite = None

# --- ২. আরডুইনো কানেকশন ---
SERIAL_PORT = '/dev/ttyACM0' 
BAUD_RATE = 9600
arduino = None

try:
    arduino = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)
    time.sleep(2)
    print(f"✅ Connected to Arduino on {SERIAL_PORT}")
except:
    try:
        arduino = serial.Serial('/dev/ttyUSB0', BAUD_RATE, timeout=1)
        print("✅ Connected to Arduino on /dev/ttyUSB0")
    except:
        print("⚠️ WARNING: Arduino not connected! Check Port.")

# --- ৩. ক্যামেরা সেটআপ ---
try:
    picam2 = Picamera2()
    # হলুদ রং ফিক্স (RGB Format)
    config = picam2.create_preview_configuration(main={"size": (640, 480), "format": "XRGB8888"})
    picam2.configure(config)
    picam2.start()
    print("✅ Picamera2 Started Successfully")
except Exception as e:
    print(f"❌ Camera Error: {e}")

# --- ৪. মডেল লোড ---
model_path = "/home/bluefox/tomato_model_v2.tflite"
interpreter = None
if tflite and os.path.exists(model_path):
    interpreter = tflite.Interpreter(model_path=model_path)
    interpreter.allocate_tensors()
    input_details = interpreter.get_input_details()
    output_details = interpreter.get_output_details()
    print("✅ AI Model Loaded!")

app = Flask(__name__)
app.config['SECRET_KEY'] = 'secret'
socketio = SocketIO(app, cors_allowed_origins="*")

# --- গ্লোবাল ভেরিয়েবল ---
recorded_steps = []
is_recording = False
is_playing = False 
is_tracking = False 
start_record_time = 0

# হারভেস্ট পজিশন
target_color = 'RED'
current_base = 90
current_shoulder = 90
current_elbow = 90

# --- ৫. বাংলা তথ্য ভাণ্ডার (AI এর জন্য) ---
DISEASE_INFO = {
    0: {"name": "ব্যাকটেরিয়াল স্পট (Bacterial Spot)", "cause": "ব্যাকটেরিয়া...", "sol": "কপার অক্সিক্লোরাইড স্প্রে করুন।", "link": "bacterial_spot"},
    1: {"name": "আগাম ধসা রোগ (Early Blight)", "cause": "ছত্রাকজনিত...", "sol": "ম্যানকোজেব স্প্রে করুন।", "link": "early_blight"},
    2: {"name": "নাবি ধসা রোগ (Late Blight)", "cause": "ছত্রাকজনিত...", "sol": "মেলোডি ডুও স্প্রে করুন।", "link": "late_blight"},
    3: {"name": "লিফ মোল্ড (Leaf Mold)", "cause": "ছত্রাকজনিত...", "sol": "কার্বেন্ডাজিম স্প্রে করুন।", "link": "leaf_mold"},
    4: {"name": "সেপ্টোরিয়া লিফ স্পট (Septoria)", "cause": "ছত্রাকজনিত...", "sol": "সুমিথিয়ন স্প্রে করুন।", "link": "septoria"},
    5: {"name": "মাকড়সার আক্রমণ (Spider Mites)", "cause": "লাল মাকড়সা...", "sol": "ভার্টিমেক স্প্রে করুন।", "link": "spider_mites"},
    6: {"name": "টার্গেট স্পট (Target Spot)", "cause": "ছত্রাকজনিত...", "sol": "এমিস্টার টপ ব্যবহার করুন।", "link": "target_spot"},
    7: {"name": "পাতা কোঁকড়ানো ভাইরাস (Yellow Leaf Curl)", "cause": "সাদা মাছি...", "sol": "ইমিডাক্লোরোপ্রিড স্প্রে করুন।", "link": "yellow_curl"},
    8: {"name": "মোজাইক ভাইরাস (Mosaic Virus)", "cause": "ভাইরাস...", "sol": "আক্রান্ত গাছ তুলে ফেলুন।", "link": "mosaic_virus"},
    9: {"name": "সুস্থ গাছ (Healthy)", "cause": "গাছ ভালো আছে।", "sol": "নিয়মিত পানি দিন।", "link": "healthy"}
}

# --- ৬. স্মার্ট স্লিপ ---
def smart_sleep(duration):
    global is_playing, is_tracking
    end_time = time.time() + duration
    while time.time() < end_time:
        if not is_playing and not is_tracking: 
            return False 
        time.sleep(0.1) 
    return True

# --- ৭. ওয়েব ইন্টারফেস (One Frame + Justice For Hadi Added) ---
HTML_CODE = """
<!DOCTYPE html>
<html>
<head>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Smart Agro-Bot (Unified)</title>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/socket.io/4.0.1/socket.io.js"></script>
    <style>
        /* ১. বডি সেটিংস: নো স্ক্রল */
        body { 
            background-color: #e8f5e9; 
            font-family: sans-serif; 
            margin: 0; padding: 5px; 
            text-align: center; 
            height: 98vh; 
            overflow: hidden; 
            display: flex; flex-direction: column;
        }

        h3 { color: #1b5e20; margin: 0 0 5px 0; font-size: 16px; flex: 0 0 auto; text-shadow: 1px 1px 1px #a5d6a7; }

        /* ২. ড্যাশবোর্ড লেআউট (৩ কলাম) */
        .dashboard {
            display: flex;
            flex: 1; 
            gap: 10px;
            justify-content: center;
            align-items: stretch; 
            max-width: 1200px;
            margin: 0 auto;
            width: 100%;
        }

        /* কলাম ডিজাইন */
        .col {
            border-radius: 8px;
            padding: 5px;
            display: flex;
            flex-direction: column;
            justify-content: center; 
            align-items: center;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }

        .col-side { 
            background: #c8e6c9; 
            border: 1px solid #81c784; 
            flex: 0 0 280px; 
        }

        .col-center { 
            flex: 0 0 400px; 
            justify-content: start;
        }

        .col-right {
             flex: 0 0 300px; 
        }

        h4 { margin: 0 0 5px 0; border-bottom: 1px solid #4caf50; padding-bottom: 2px; font-size: 14px; color: #1b5e20; width: 100%; text-align: center;}

        /* ভিডিও বক্স */
        .video-box { 
            width: 100%; 
            border: 2px solid #2e7d32; 
            background: black; 
            border-radius: 5px; 
            line-height: 0;
            margin-bottom: 5px;
            box-shadow: 0 2px 5px rgba(0,0,0,0.2);
        }
        img { width: 100%; height: auto; display: block; }

        /* বাটন ও বক্স */
        .box { background: rgba(255,255,255,0.6); padding: 4px; border-radius: 4px; margin-bottom: 4px; border: 1px solid #a5d6a7; width: 96%; }
        
        button { padding: 4px 2px; font-weight: bold; border: none; border-radius: 3px; cursor: pointer; color: white; font-size: 11px; transition: 0.2s; }
        button:active { transform: scale(0.95); }
        
        .btn-full { width: 98%; }
        .btn-half { width: 48%; margin: 1px; }

        /* বাটন কালার */
        .scan { background: #E91E63; width: 100%; padding: 8px; font-size: 13px; border-radius: 5px; box-shadow: 0 2px 0 #ad1457;}
        .btn-check { background: #7e57c2; margin: 1px;} .btn-red { background: #e53935; } .btn-green { background: #43a047; }
        .btn-pump-on { background: #039be5; margin: 1px;} .btn-pump-off { background: #d32f2f; margin: 1px;} .btn-home { background: #009688; margin: 1px;}

        /* Car Controls */
        .go { background: #43a047; width: 55px; height: 45px; font-size: 18px; border-radius: 5px;} 
        .stop { background: #d32f2f; width: 55px; height: 45px; font-size: 14px; border-radius: 5px;} 
        .turn { background: #ffa000; width: 55px; height: 45px; font-size: 18px; border-radius: 5px;}
        .mode { background: #1976d2; border-radius: 5px;}

        /* Sliders */
        .slider-grid { display: grid; grid-template-columns: 1fr; gap: 3px; width: 100%; }
        .slider-wrapper { text-align: left; background: rgba(255,255,255,0.8); padding: 2px 5px; border-radius: 3px; font-size: 10px; border: 1px solid #c8e6c9;}
        input[type=range] { width: 100%; margin: 2px 0 0 0; cursor: pointer; height: 8px;}
        label { display: flex; justify-content: space-between; color: #1b5e20; margin-bottom: 0;}
        span { color: #e65100; font-weight: bold; }

        /* Result Popup */
        #result-box { display:none; position: absolute; top: 15%; left: 50%; transform: translateX(-50%); width: 260px; padding: 10px; border: 2px solid white; border-radius: 8px; background: rgba(0,50,0,0.9); text-align: left; font-size: 11px; color: white; z-index: 999; box-shadow: 0 4px 15px rgba(0,0,0,0.5);}

        /* 2 Status Boxes */
        .status-box { font-size: 11px; font-weight: bold; background: #a5d6a7; padding: 6px 12px; border-radius: 10px; color: #1b5e20; display: inline-block; margin-top: 10px; width: 85%;}
        
        .rec-panel { display:flex; gap:2px; width: 100%; margin-top: 4px;}
        .rec-panel button { flex:1; font-size: 9px; padding: 6px 0; margin: 1px;}

        /* --- Justice for Hadi CSS --- */
        .hadi-container { 
            margin-top: 15px; 
            background: rgba(255, 255, 255, 0.7); 
            padding: 10px; 
            border-radius: 10px; 
            border: 2px solid #d32f2f; 
            width: 90%; 
            display: flex; 
            flex-direction: column; 
            align-items: center;
        }
        .hadi-img { 
            width: 100px; 
            height: 100px; 
            border-radius: 50%; 
            border: 3px solid #d32f2f; 
            object-fit: cover; 
            margin-bottom: 5px;
        }
        .hadi-text { 
            color: #d32f2f; 
            font-weight: bold; 
            font-size: 15px; 
            margin: 0; 
            text-shadow: 1px 1px 1px #ffcdd2;
        }
    </style>
</head>
<body>
    <h3>🚜 Smart Agro-Bot (UIU)</h3>
    
    <div class="dashboard">
        <div class="col col-side">
            <h4>🚗 Car Control</h4>
            
            <div style="display: flex; justify-content: space-between; gap: 8px; width: 90%; margin-bottom: 15px;">
                <button class="mode" style="flex: 1; padding: 8px 0; font-size: 13px;" onclick="sendCar('M')">Manual</button>
                <button class="mode" style="flex: 1; padding: 8px 0; font-size: 13px;" onclick="sendCar('U')">Auto</button>
            </div>
            
            <div style="background:rgba(255,255,255,0.5); padding:15px; border-radius:10px; border:1px solid #a5d6a7; width: 80%;">
                <div style="margin-bottom: 5px;"><button class="go" onclick="sendCar('w')">▲</button></div>
                <div style="display: flex; gap: 5px; justify-content: center; margin-bottom: 5px;">
                    <button class="turn" onclick="sendCar('a')">◀</button>
                    <button class="stop" onclick="sendCar('x')">■</button>
                    <button class="turn" onclick="sendCar('d')">▶</button>
                </div>
                <div><button class="go" onclick="sendCar('s')">▼</button></div>
            </div>

            <p id="car-status" class="status-box">Car Ready...</p>
        </div>

        <div class="col col-center">
            <div class="video-box"><img src="{{ url_for('video_feed') }}"></div>
            <button class="scan" onclick="scanDisease()">📸 পাতা স্ক্যান করুন (AI Doctor)</button>
            
            <div id="result-box">
                <div style="text-align:right;"><button onclick="document.getElementById('result-box').style.display='none'" style="background:red; width:20px; height:20px; padding:0;">X</button></div>
                <div id="d-name" style="font-size:14px; font-weight:bold; text-align:center; color:#ffeb3b;">...</div>
                <div style="text-align:center; color:#00e676;">সঠিকতা: <span id="d-acc">0</span>%</div>
                <hr style="margin:4px 0; border-color: #555;">
                <b>⚠️ কারণ:</b> <span id="d-cause">...</span><br>
                <b>💊 সমাধান:</b> <span id="d-sol">...</span><br>
                <div style="text-align:center; margin-top:8px;">
                    <a id="d-link" href="#" target="_blank" style="color:#4fc3f7; text-decoration:none; font-weight:bold;">বিস্তারিত দেখুন 🔗</a>
                </div>
            </div>

            <div class="hadi-container">
                <img src="{{ url_for('static', filename='hadi.jpg') }}" class="hadi-img">
                <p class="hadi-text">#JusticeForHadi</p>
                <p style="margin: 5px 0 0 0; color: #1b5e20; font-weight: bold; font-size: 13px;">Team Bootstrap Agro-Bot</p>
                <p style="margin: 2px 0 0 0; color: #2e7d32; font-size: 11px;">United International University (UIU)</p>
            </div>
        </div>

        <div class="col col-side col-right">
            <h4>🦾 Arm Control</h4>
            
            <div class="box">
                <div style="display:flex; justify-content:center;">
                    <button class="btn-red btn-half" onclick="harvest('RED')">🔴 Red</button>
                    <button class="btn-green btn-half" onclick="harvest('GREEN')">🟢 Green</button>
                </div>
            </div>

            <div class="box" style="display: flex; gap: 2px;">
                <button class="btn-check" style="flex:1;" onclick="checkSoil()">🔍 Soil</button>
                <button class="btn-pump-on" style="flex:1;" onclick="pumpCtrl(1)">💧Pump ON</button>
                <button class="btn-pump-off" style="flex:1;" onclick="pumpCtrl(0)">Pump OFF</button>
            </div>

            <div class="box">
                <div class="slider-grid">
                    <div class="slider-wrapper"><label>Grip <span id="v_Gripper">130</span></label><input type="range" min="0" max="130" value="130" id="Gripper" oninput="sendArm(this)"></div>
                    <div class="slider-wrapper"><label>Elbow <span id="v_Elbow">90</span></label><input type="range" min="0" max="180" value="90" id="Elbow" oninput="sendArm(this)"></div>
                    <div class="slider-wrapper"><label>Shldr <span id="v_Shoulder">90</span></label><input type="range" min="0" max="180" value="90" id="Shoulder" oninput="sendArm(this)"></div>
                    <div class="slider-wrapper"><label>Base <span id="v_Base">90</span></label><input type="range" min="0" max="180" value="90" id="Base" oninput="sendArm(this)"></div>
                </div>
            </div>
            
            <button class="btn-home btn-full" onclick="goHome()">🏠 RESET ARM</button>
            
            <div class="rec-panel">
                <button id="btnRec" onclick="toggleRec()" style="background:#fbc02d; color:black;">● REC</button>
                <button onclick="playOnce()" style="background:#29b6f6;">▶ 1x</button>
                <button onclick="playLoop()" style="background:#66bb6a;">↻ Loop</button>
                <button onclick="stopPlay()" style="background:#ef5350;">■ STOP</button>
            </div>
            
            <p id="arm-status" class="status-box">Arm Ready...</p>
        </div>
    </div>

    <script>
        var socket = io();
        var recording = false;
        
        socket.on('status_msg', function(msg) { document.getElementById("arm-status").innerText = msg; });
        socket.on('update_ui', function(data) { document.getElementById(data.id).value = data.val; document.getElementById("v_" + data.id).innerText = data.val; });

        function sendArm(el) { document.getElementById("v_" + el.id).innerText = el.value; socket.emit('move', {id: el.id, val: el.value}); }
        function checkSoil() { document.getElementById("arm-status").innerText = "Checking soil..."; socket.emit('check_sensor'); }
        function pumpCtrl(val) { socket.emit('move', {id: 'Pump', val: val}); }
        function harvest(color) { socket.emit('harvest_request', color); }
        
        function toggleRec() {
            var btn = document.getElementById("btnRec");
            if (!recording) { recording = true; btn.innerText = "■ STOP"; socket.emit('rec_ctrl', 'start'); } 
            else { recording = false; btn.innerText = "● REC"; socket.emit('rec_ctrl', 'stop'); }
        }
        function playOnce() { socket.emit('play_ctrl', 'once'); }
        function playLoop() { socket.emit('play_ctrl', 'loop'); }
        function stopPlay() { socket.emit('play_ctrl', 'stop'); }
        function goHome() { socket.emit('go_home'); }
        
        function sendCar(c){ 
            fetch('/command?cmd='+c); 
            let msg = "Car Ready...";
            if (c === 'w') msg = "Moving Forward...";
            else if (c === 's') msg = "Moving Backward...";
            else if (c === 'a') msg = "Turning Left...";
            else if (c === 'd') msg = "Turning Right...";
            else if (c === 'x') msg = "Car Stopped";
            else if (c === 'M') msg = "Mode: Manual";
            else if (c === 'U') msg = "Mode: Auto";
            document.getElementById('car-status').innerText = msg;
        }
        
        document.addEventListener('keydown', function(event) {
            const key = event.key;
            if (key === "ArrowUp" || key === "8") sendCar('w');
            else if (key === "ArrowDown" || key === "2") sendCar('s');
            else if (key === "ArrowLeft" || key === "4") sendCar('a');
            else if (key === "ArrowRight" || key === "6") sendCar('d');
            else if (key === "x" || key === "5" || key === " ") sendCar('x');
        });

        function scanDisease() {
            var box = document.getElementById('result-box');
            box.style.display = 'block';
            document.getElementById('d-name').innerText = "অপেক্ষা করুন...";
            fetch('/predict')
            .then(res => res.json())
            .then(data => {
                document.getElementById('d-name').innerText = data.name;
                document.getElementById('d-acc').innerText = data.accuracy;
                document.getElementById('d-cause').innerText = data.cause;
                document.getElementById('d-sol').innerText = data.sol;
                document.getElementById('d-link').href = "/" + data.link; 
                if(data.action === "Spray") {
                    document.getElementById('d-name').style.color = "#ff5252";
                    alert("⚠️ রোগ ধরা পড়েছে!");
                } else {
                    document.getElementById('d-name').style.color = "#69f0ae";
                }
            })
            .catch(err => { document.getElementById('d-name').innerText = "এরর!"; });
        }
    </script>
</body>
</html>
"""

# --- ৮. ভিশন প্রসেসিং ---
def process_frame_tracking(frame):
    global current_base, is_tracking, target_color
    if not is_tracking: return frame
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mask = None
    if target_color == 'RED':
        lower1 = np.array([0, 120, 70]); upper1 = np.array([10, 255, 255])
        lower2 = np.array([170, 120, 70]); upper2 = np.array([180, 255, 255])
        mask = cv2.inRange(hsv, lower1, upper1) + cv2.inRange(hsv, lower2, upper2)
    elif target_color == 'GREEN':
        mask = cv2.inRange(hsv, np.array([35, 50, 50]), np.array([85, 255, 255]))
    if mask is not None:
        contours, _ = cv2.findContours(mask, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
        if contours:
            largest = max(contours, key=cv2.contourArea)
            x, y, w, h = cv2.boundingRect(largest)
            if w > 20:
                cv2.rectangle(frame, (x, y), (x+w, y+h), (0, 255, 0), 2)
                cx = x + w // 2
                center_x = 320 // 2
                if cx < center_x - 30:
                    current_base += 1
                    if current_base > 180: current_base = 180
                    send_arduino(0, current_base)
                elif cx > center_x + 30:
                    current_base -= 1
                    if current_base < 0: current_base = 0
                    send_arduino(0, current_base)
    return frame

def gen_frames():
    while True:
        try:
            array = picam2.capture_array()
            frame = cv2.cvtColor(array, cv2.COLOR_RGBA2RGB)
            frame = cv2.resize(frame, (320, 240))
            frame = process_frame_tracking(frame)
            ret, buffer = cv2.imencode('.jpg', frame)
            yield (b'--frame\r\n' b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')
        except: pass

# --- ৯. হেল্পার ফাংশন ---
def send_arduino(ch, ang):
    if arduino and arduino.is_open:
        try:
            # আরডুইনোর parseInt() এর জন্য স্পেস ফরম্যাট এবং শেষে \n ব্যবহার করা হয়েছে
            command = f"{ch} {ang}\n" 
            arduino.write(command.encode())
            arduino.flush()
        except: pass

def get_id(name): 
    if name == 'Pump': return 8
    return {'Base':0, 'Shoulder':1, 'Elbow':2, 'Gripper':3}.get(name, 0)

def get_name(ch): return {0:'Base', 1:'Shoulder', 2:'Elbow', 3:'Gripper'}.get(ch, 'Unknown')

def get_distance():
    if arduino and arduino.is_open:
        arduino.reset_input_buffer()
        # হারভেস্ট ডিস্টেন্স চেক কমান্ড
        arduino.write(b"98 0\n") 
        time.sleep(0.1)
        if arduino.in_waiting:
            try:
                line = arduino.readline().decode().strip()
                if "D:" in line: return int(line.split(":")[1])
            except: pass
    return 100

# --- ১০. হারভেস্ট লজিক ---
def harvest_thread_func(color):
    global is_tracking, target_color, current_base, current_shoulder, current_elbow
    target_color = color
    is_tracking = True
    socketio.emit('status_msg', f"Tracking {color}...")
    send_arduino(3, 90)
    if not smart_sleep(2): return 
    dist = get_distance()
    socketio.emit('status_msg', f"Distance: {dist}cm")
    if dist > 30 or dist == 0:
        socketio.emit('status_msg', "Too far! Stopping.")
        is_tracking = False; return
    socketio.emit('status_msg', "Approaching...")
    for i in range(20):
        if not is_tracking: return 
        dist = get_distance()
        if dist <= 7 and dist > 0: break
        current_shoulder += 2; current_elbow -= 2
        send_arduino(1, current_shoulder); send_arduino(2, current_elbow)
        if not smart_sleep(0.5): return 
    socketio.emit('status_msg', "Grabbing (Safety 130)...")
    if not smart_sleep(0.5): return
    send_arduino(3, 130)
    if not smart_sleep(1): return
    socketio.emit('status_msg', "Pulling Back...")
    current_shoulder = 90; current_elbow = 90
    send_arduino(1, 90); send_arduino(2, 90)
    if not smart_sleep(1.5): return
    socketio.emit('status_msg', "Dropping at 160°...")
    send_arduino(0, 160)
    if not smart_sleep(2): return
    send_arduino(3, 90)
    if not smart_sleep(1): return
    send_arduino(0, 90)
    current_base = 90; is_tracking = False
    socketio.emit('status_msg', "Done.")

def playback_loop(mode):
    global is_playing
    if not recorded_steps: return
    # প্রাথমিক পজিশনে যাওয়া
    send_arduino(recorded_steps[0]['ch'], recorded_steps[0]['ang'])
    socketio.emit('update_ui', {'id': get_name(recorded_steps[0]['ch']), 'val': recorded_steps[0]['ang']})
    time.sleep(1)
    while is_playing:
        for step in recorded_steps:
            if not is_playing: break
            if not smart_sleep(step['delay']): return 
            send_arduino(step['ch'], step['ang'])
            socketio.emit('update_ui', {'id': get_name(step['ch']), 'val': step['ang']})
        if not is_playing: break
        # রিসেট বিফোর লুপ
        send_arduino(0, 90); send_arduino(1, 90); send_arduino(2, 90); send_arduino(3, 130)
        socketio.emit('update_ui', {'id': 'Gripper', 'val': 130})
        if not smart_sleep(2): return
        if mode == 'once': break 
    is_playing = False
    socketio.emit('status_msg', "Stopped arm")

# --- ১১. রাউটস (ফাইল রেন্ডার সহ) ---
@app.route('/')
def index(): return render_template_string(HTML_CODE)
@app.route('/video_feed')
def video_feed(): return Response(gen_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')
@app.route('/command')
def command():
    cmd = request.args.get('cmd')
    if arduino and arduino.is_open:
        try: arduino.write(cmd.encode())
        except: pass
    return "OK"
@app.route('/predict')
def predict():
    if not interpreter:
        return jsonify({"name": "Error", "cause": "Model Error", "sol": "Check System", "link": "#", "accuracy": 0})
    stream = io.BytesIO()
    picam2.capture_file(stream, format='jpeg')
    img = Image.open(stream).convert('RGB').resize((224, 224))
    input_data = np.expand_dims(np.array(img, dtype=np.float32) / 255.0, axis=0)
    interpreter.set_tensor(input_details[0]['index'], input_data)
    interpreter.invoke()
    output_data = interpreter.get_tensor(output_details[0]['index'])
    idx = int(np.argmax(output_data))
    accuracy = round(float(np.max(output_data)) * 100, 2)
    classes = ["Tomato___Bacterial_spot", "Tomato___Early_blight", "Tomato___Late_blight", "Tomato___Leaf_Mold", "Tomato___Septoria_leaf_spot", "Tomato___Spider_mites Two-spotted_spider_mite", "Tomato___Target_Spot", "Tomato___Tomato_Yellow_Leaf_Curl_Virus", "Tomato___Tomato_mosaic_virus", "Tomato___healthy"]
    info = DISEASE_INFO.get(idx, {"name": "অজানা রোগ", "cause": "শনাক্ত করা যায়নি", "sol": "পরামর্শ নিন", "link": "#"})
    action = "None"
    if classes[idx] != "Tomato___healthy":
        action = "Spray"
        if arduino and arduino.is_open: arduino.write(b'p')
    if not os.path.exists("Scan_History"): os.makedirs("Scan_History")
    filename = f"Scan_History/{classes[idx]}_{accuracy}%_{datetime.now().strftime('%d-%m-%Y_%H-%M-%S')}.jpg"
    img.save(filename)
    return jsonify({"name": info["name"], "cause": info["cause"], "sol": info["sol"], "link": info["link"], "action": action, "accuracy": accuracy})

@app.route('/<page_name>')
def show_disease_page(page_name):
    try:
        return render_template(f'{page_name}.html')
    except:
        return f"<h1>Error: {page_name}.html not found in templates folder!</h1>"

# Socket Events 
@socketio.on('move')
def on_move(data):
    global is_recording, start_record_time, current_base, current_shoulder, current_elbow
    ch = get_id(data['id']); ang = int(data['val'])
    if data['id'] == 'Pump':
        socketio.emit('status_msg', "Pump ON" if ang == 1 else "Pump OFF")
    
    # পাইথন মেমোরি আপডেট (যাতে রিসেট দিলে ঠিক পজিশনে থাকে)
    if ch == 0: current_base = ang
    elif ch == 1: current_shoulder = ang
    elif ch == 2: current_elbow = ang
    
    # আরডুইনোকে কমান্ড পাঠানো
    send_arduino(ch, ang)
    
    if is_recording and ch != 8:
        t = time.time()
        recorded_steps.append({'ch': ch, 'ang': ang, 'delay': t - start_record_time})
        start_record_time = t

@socketio.on('harvest_request')
def on_harvest(color): 
    global is_tracking
    if not is_tracking: threading.Thread(target=harvest_thread_func, args=(color,)).start()

@socketio.on('check_sensor')
def on_check(): 
    # সয়েল সেন্সর চেক কমান্ড
    send_arduino(99, 0)

@socketio.on('rec_ctrl')
def on_rec(cmd):
    global is_recording, start_record_time, recorded_steps
    if cmd == 'start': is_recording = True; recorded_steps = []; start_record_time = time.time(); socketio.emit('status_msg', "Recording...")
    else: is_recording = False; socketio.emit('status_msg', f"Saved {len(recorded_steps)} steps.")

@socketio.on('play_ctrl')
def on_play(cmd):
    global is_playing, is_tracking
    if cmd == 'stop': 
        is_playing = False; is_tracking = False 
        send_arduino(8, 0) 
        socketio.emit('status_msg', "Stopped arm") 
    elif not is_playing: 
        is_playing = True
        threading.Thread(target=playback_loop, args=(cmd,)).start()

@socketio.on('go_home')
def on_go_home():
    global is_playing, is_tracking, current_base, current_shoulder, current_elbow
    is_playing = False; is_tracking = False 
    send_arduino(8, 0) 
    
    # ১. পাইথন মেমোরি রিসেট
    current_base = 90; current_shoulder = 90; current_elbow = 90
    
    socketio.emit('status_msg', "Resetting Arm...")
    
    # ২. আরডুইনো হার্ডওয়্যার রিসেট (মাঝখানে সামান্য ডিলে যাতে জ্যাম না লাগে)
    send_arduino(3, 130); time.sleep(0.2)
    send_arduino(1, 90); time.sleep(0.2)
    send_arduino(2, 90); time.sleep(0.2)
    send_arduino(0, 90)
    
    # ৩. ওয়েব ইন্টারফেসের স্লাইডার আপডেট
    socketio.emit('update_ui', {'id': 'Base', 'val': 90})
    socketio.emit('update_ui', {'id': 'Shoulder', 'val': 90})
    socketio.emit('update_ui', {'id': 'Elbow', 'val': 90})
    socketio.emit('update_ui', {'id': 'Gripper', 'val': 130})
    socketio.emit('status_msg', "Reset Done ✅")

if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=5000, debug=False)

