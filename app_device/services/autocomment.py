# app_device/services/autocomment.py
import re
import random
import time
import xml.etree.ElementTree as ET

# Đổi đường dẫn import để gọi ADBDevice từ file adb_core.py mới
from app_device.services.adb_core import ADBDevice, _adb

def spin_text(text: str) -> str:
    """Xử lý Spin Text dạng {Tuyệt vời|Hay quá|Đỉnh} shop ơi!"""
    if not text: return ""
    pattern = r'\{([^{}]*)\}'
    while re.search(pattern, text):
        match = re.search(pattern, text)
        choices = match.group(1).split('|')
        replacement = random.choice(choices)
        text = text[:match.start()] + replacement + text[match.end():]
    return text

def run_auto_comment(req_data: dict) -> dict:
    """Thực thi comment, nhận đầu vào là dictionary từ Celery Task"""
    
    # Lấy dữ liệu từ dict
    device_id = req_data.get('device_id')
    package_facebook = req_data.get('package_facebook', 'com.facebook.katana')
    target = req_data.get('target', '').strip()
    raw_content = req_data.get('content', '')

    device = ADBDevice(device_id, package_facebook)
    
    # 1. Spin nội dung comment
    final_comment = spin_text(raw_content)
    if not final_comment:
        return {"success": False, "message": "Nội dung comment trống!"}
        
    print(f"Bắt đầu Comment: '{final_comment}'")

    # 2. Xử lý Link & Mở Link
    link = target
    if link.startswith("http") and "/share/" not in link:
        link = f"fb://faceweb/f?href={link}"
        
    print(f"Đang mở link: {link}")
    if not device.goto_link(link):
        return {"success": False, "message": "Không mở được link Facebook."}
        
    device.delay(3)
    
    # ==========================================
    # 3. TÌM Ô NHẬP LIỆU (CUỘN ĐỂ TÌM)
    # ==========================================
    print("Đang tìm khu vực bình luận...")
    input_box_activated = False
    
    for attempt in range(6):
        xml = device.dump_xml()
        if not xml:
            device.delay(1)
            continue

        input_keywords = ["Write a comment", "Viết bình luận", "Write a public", "bình luận công khai"]
        input_nodes = []
        for kw in input_keywords:
            nodes = device.get_nodes_containing_text(xml, kw, min_top=150, case_insensitive=True)
            if nodes: input_nodes.extend(nodes)
                
        if input_nodes:
            target_node = sorted(input_nodes, key=lambda x: x[1].center_y)[-1]
            print(f"Đã thấy ô nhập liệu. Chọc X=500, Y={target_node[1].center_y}")
            
            device.tap(500, target_node[1].center_y)
            device.delay(0.5)
            device.tap(500, target_node[1].center_y)
            device.delay(2.0)
            
            input_box_activated = True
            break
            
        btn_keywords = ["Comment", "Bình luận", "Reply", "Trả lời"]
        btn_nodes = []
        for kw in btn_keywords:
            nodes = device.get_nodes_containing_text(xml, kw, min_top=300, case_insensitive=True)
            if nodes: btn_nodes.extend(nodes)
                
        if btn_nodes:
            target_node = btn_nodes[0]
            print(f"Đã thấy nút Bình luận. Mở Comment Sheet...")
            device.tap(target_node[1].center_x, target_node[1].center_y)
            device.delay(2.5)
            continue 
            
        print(f"Chưa thấy (Lần {attempt+1}/6). Đang vuốt xuống để tìm...")
        device.swipe(500, 1600, 500, 500, duration_ms=600)
        device.delay(1.5)

    if not input_box_activated:
        return {"success": False, "message": "Đã vuốt hết bài nhưng không tìm thấy nút Bình luận."}

    # ==========================================
    # 4. GÕ CHỮ
    # ==========================================
    print(f"Tiến hành nhập text: '{final_comment}'")
    device.input_text(final_comment)
    device.delay(1.5)
    
    # ==========================================
    # 5. DẬP ENTER ĐỂ GỬI (BỎ QUA TÌM NÚT GỬI)
    # ==========================================
    print("Dập Enter vật lý (Keycode 66)...")
    _adb("shell", "input", "keyevent", "66", device_id=device.device_id)
    device.delay(1.5)
    _adb("shell", "input", "keyevent", "66", device_id=device.device_id)
    device.delay(2)

    # ==========================================
    # 6. TÌM NÚT GỬI (BẮT BUỘC CLICK NẾU ENTER XỊT)
    # ==========================================
    print("Đang tìm nút Gửi (Send)...")
    submit_success = False
    
    for attempt in range(3):
        xml = device.dump_xml()
        
        send_keywords = ["Send", "Gửi"]
        send_nodes = []
        for kw in send_keywords:
            nodes = device.get_nodes_containing_text(xml, kw, min_top=100, case_insensitive=True)
            if nodes: send_nodes.extend(nodes)
                
        if send_nodes:
            valid_send_nodes = [n for n in send_nodes if n[1].center_x > 700]
            
            if valid_send_nodes:
                target_node = valid_send_nodes[0]
                print(f"Đã thấy nút Gửi tại X={target_node[1].center_x}, Y={target_node[1].center_y}. Click ngay!")
                device.tap(target_node[1].center_x, target_node[1].center_y)
                submit_success = True
                break
            else:
                target_node = send_nodes[0]
                print(f"Fallback: Bấm nút Gửi tại X={target_node[1].center_x}, Y={target_node[1].center_y}")
                device.tap(target_node[1].center_x, target_node[1].center_y)
                submit_success = True
                break
                
        print(f"Chưa thấy nút Gửi (Lần {attempt+1}/3). Đợi FB load...")
        device.delay(1.5)
        
    if submit_success:
        device.delay(2) 
        return {"success": True, "message": "Đã click nút Gửi comment thành công!", "data": {"comment": final_comment}}
    else:
        return {"success": False, "message": "Đã gõ chữ nhưng không tìm thấy nút Gửi để click.", "data": {"comment": final_comment}}