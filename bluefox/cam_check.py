from flask import Flask, Response
import cv2

app = Flask(__name__)

# পাই ৫-এর মেমোরি এরর এড়াতে GStreamer পাইপলাইন
pipeline = "libcamerasrc ! video/x-raw, width=640, height=480, framerate=30/1 ! videoconvert ! appsink"
cap = cv2.VideoCapture(pipeline, cv2.CAP_GSTREAMER)

def gen_frames():
    while True:
        success, frame = cap.read()
        if not success:
            print("Error: Camera frame capture failed!")
            break
        else:
            # ইমেজ কোয়ালিটি ৩০% রাখা হয়েছে দ্রুত লোড হওয়ার জন্য
            ret, buffer = cv2.imencode('.jpg', frame, [int(cv2.IMWRITE_JPEG_QUALITY), 30])
            yield (b'--frame\r\n' b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')

@app.route('/')
def index():
    return '<html><body style="background:#000; text-align:center;"><h2 style="color:white;">GAU Camera Live Test</h2><img src="/video_feed" style="width:90%; border:5px solid #00ff00;"></body></html>'

@app.route('/video_feed')
def video_feed():
    return Response(gen_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')

if __name__ == '__main__':
    print("Camera server starting at http://10.40.152.160:5000")
    app.run(host='0.0.0.0', port=5000)

