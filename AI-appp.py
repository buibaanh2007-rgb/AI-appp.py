import requests
from flask import Flask, request, send_file
from gtts import gTTS
import os
import speech_recognition as sr

app = Flask(__name__)
recognizer = sr.Recognizer()

print("[Server] Đã sẵn sàng chạy theo yêu cầu mới!")


@app.route("/")
def home():
    return "AI Speaker Server Running!"


@app.route("/process-audio", methods=["POST"])
def process_audio():
    # Kiểm tra xem đây là sự kiện hệ thống (như lúc boot/kết nối) hay là audio gửi lên
    # (Dùng định dạng JSON để nhận sự kiện kết nối từ ESP32 nếu cần, hoặc nhận trực tiếp octet-stream)
    if request.is_json:
        data = request.get_json()
        event_type = data.get("type", "")

        reply_text = ""
        if event_type == "boot" or event_type == "connected":
            reply_text = "Kết nối server thành công"

        if reply_text:
            print(f"[Server] Sự kiện hệ thống - Phản hồi: {reply_text}")
            mp3_path = "response.mp3"
            raw_pcm_reply = "response.pcm"

            tts = gTTS(text=reply_text, lang="vi")
            tts.save(mp3_path)
            os.system(
                f"ffmpeg -y -i {mp3_path} -f s16le -acodec pcm_s16le -ar 16000 -ac 1 {raw_pcm_reply} > /dev/null 2>&1"
            )

            if os.path.exists(raw_pcm_reply):
                return send_file(
                    raw_pcm_reply, mimetype="application/octet-stream"
                )

        return "", 204

    # Xử lý luồng âm thanh thô do ESP32 gửi lên khi thu âm
    audio_data = request.data
    if len(audio_data) < 1000:
        return "", 204

    raw_pcm_path = "input_temp.pcm"
    wav_path = "input_temp.wav"

    with open(raw_pcm_path, "wb") as f:
        f.write(audio_data)

    # Chuyển đổi PCM sang WAV bằng ffmpeg
    os.system(
        f"ffmpeg -y -f s16le -ar 16000 -ac 1 -i {raw_pcm_path} {wav_path} > /dev/null 2>&1"
    )

    spoken_text = ""
    try:
        with sr.AudioFile(wav_path) as source:
            audio = recognizer.record(source)
            spoken_text = recognizer.recognize_google(
                audio, language="vi-VN"
            ).lower()
            print(f"[Server] Nghe được: '{spoken_text}'")
    except sr.UnknownValueError:
        print("[Server] Không nghe rõ nội dung.")
        return "", 204
    except sr.RequestError as e:
        print(f"[Server] Lỗi kết nối Google STT: {e}")
        return "", 500

    reply_text = ""

    # Đúng yêu cầu: Chỉ phản hồi khi nghe từ "xin chào"
    if "xin chào" in spoken_text or "chào" in spoken_text:
        reply_text = "Chào bạn"
    elif "nhiệt độ" in spoken_text or "nhiệt" in spoken_text:
        reply_text = "nhiệt độ 34 độ C"
    elif "mấy giờ rồi" in spoken_text or "giờ" in spoken_text:
        reply_text = "hiện tại là 3 giờ chiều"
    elif "thời tiết" in spoken_text:
      try:
         response = requests.get("https://wttr.in/HaNam?format=j1")
         if response.status_code == 200:
             data = response.json()
             temp = data['current_condition'][0]['temp_C']
             humidity = data['current_condition'][0]['humidity']
             reply_text = f"Nhiệt độ Hà Nam là {temp} độ C và độ ẩm là {humidity} phần trăm"
         else:
                reply_text = "Không lấy được dữ liệu thời tiết"
      except Exception as e:
            print(f"[Lỗi thời tiết chi tiết]: {e}")
            reply_text = "Lỗi kết nối thời tiết"
    else:
        # Không khớp yêu cầu thì bỏ qua, không nói gì thêm
        return "", 204

    print(f"[Server] Phản hồi: {reply_text}")

    mp3_path = "response.mp3"
    raw_pcm_reply = "response.pcm"

    tts = gTTS(text=reply_text, lang="vi")
    tts.save(mp3_path)

    os.system(
        f"ffmpeg -y -i {mp3_path} -f s16le -acodec pcm_s16le -ar 16000 -ac 1 {raw_pcm_reply} > /dev/null 2>&1"
    )

    if os.path.exists(raw_pcm_reply):
        return send_file(raw_pcm_reply, mimetype="application/octet-stream")
    else:
        return "", 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=True)
