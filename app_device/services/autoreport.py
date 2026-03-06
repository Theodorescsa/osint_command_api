# app_device/services/autoreport.py
import xml.etree.ElementTree as ET
import time
import random

# Đổi đường dẫn import để gọi ADBDevice từ file adb_core.py mới
from app_device.services.adb_core import ADBDevice, Bounds

# Dữ liệu map lý do Report
PARENT_REASONS = [
    "Problem involving someone under 18",
    "Bullying, harassment or abuse",
    "Suicide or self-harm",
    "Violent, hateful or disturbing content",
    "Selling or promoting restricted items",
    "Adult content",
    "Scam, fraud or false information"
]

CHILD_REASONS = {
    "Problem involving someone under 18": ["Threatening to share my nude images", "Seems like sexual exploitation", "Sharing someone’s nude images", "Bullying or harassment", "Physical abuse"],
    "Bullying, harassment or abuse": ["Threatening to share my nude images", "Seems like sexual exploitation", "Seems like human trafficking"],
    "Suicide or self-harm": ["Suicide or self-injury", "Eating disorder"],
    "Violent, hateful or disturbing content": ["Credible threat to safety", "Seems like terrorism", "Calling for violence", "Seems like organized crime", "Promoting hate", "Showing violence, death or severe injury", "Animal abuse"],
    "Selling or promoting restricted items": ["Drugs", "Weapons", "Animals"],
    "Adult content": ["Threatening to share my nude images", "Seems like prostitution", "My nude images have been shared", "Seems like sexual exploitation", "Nudity or sexual activity"],
    "Scam, fraud or false information": ["Fraud or scam", "Sharing false information", "Spam", "Pretending to be a business"]
}

def get_clickable_rows_by_bounds(xml_data: str, min_y: int, max_y: int, min_h: int, max_h: int):
    if not xml_data.strip(): return []
    try: root = ET.fromstring(xml_data)
    except: return []
    
    rows = []
    for elem in root.iter():
        if elem.get('clickable') == 'true':
            b = Bounds.from_string(elem.get('bounds', ''))
            if b:
                h = b.bottom - b.top
                if min_y <= b.top and b.bottom <= max_y and min_h <= h <= max_h:
                    rows.append({
                        'elem': elem, 'bounds': b, 
                        'center_x': b.center_x, 'center_y': b.center_y
                    })
    rows.sort(key=lambda r: r['center_y'])
    return rows

def is_find_more_friends_screen(device: ADBDevice, xml_data: str) -> bool:
    if not xml_data: return False
    check_texts = ["Find More Friends", "Add friend", "Remove"]
    if device.exist_node_any(xml_data, check_texts, check_texts):
        return True
    return False

def is_report_screen(device: ADBDevice, xml_data: str) -> bool:
    if not xml_data: return False
    try: root = ET.fromstring(xml_data)
    except: return False
    
    has_top_right_close = False
    for elem in root.iter():
        if elem.get('clickable') == 'true' and elem.get('content-desc') in ['Close', 'Đóng']:
            b = Bounds.from_string(elem.get('bounds', ''))
            if b and b.center_y < 300 and b.center_x > 1100:
                has_top_right_close = True
                break
                
    if not has_top_right_close: return False
    
    rows = get_clickable_rows_by_bounds(xml_data, min_y=420, max_y=950, min_h=90, max_h=220)
    return len(rows) == 2

def resolve_choice(choice: str, options: list[str]) -> str:
    if not options: return ""
    if not choice or choice.lower() == "random" or choice not in options:
        return random.choice(options)
    return choice

def try_select_reason_by_text_or_index(device: ADBDevice, text: str, index_1_based: int) -> bool:
    timeout = 25
    start_time = time.time()
    
    short_keyword = text.split()[0] if text else ""
    if short_keyword.lower() in ["problem", "something", "seems", "calling", "violent,"]:
        short_keyword = text.split(",")[0] if "," in text else text

    while time.time() - start_time < timeout:
        xml = device.dump_xml()
        if not xml: 
            device.delay(1)
            continue
            
        try:
            root = ET.fromstring(xml)
            target_y = -1
            match_text = ""
            
            for elem in root.iter():
                t = elem.get('text', '')
                c = elem.get('content-desc', '')
                content = f"{t} {c}".lower()
                
                if text.lower() in content or (short_keyword and short_keyword.lower() in content):
                    from app_device.services.adb_core import Bounds
                    b = Bounds.from_string(elem.get('bounds', ''))
                    if b and b.top > 100: 
                        target_y = b.center_y
                        match_text = t if t else c
                        break
            
            if target_y != -1:
                print(f"[Text Search] Thấy chữ '{match_text}' khớp '{text}'. Chọc thẳng (X=500, Y={target_y})")
                device.tap(500, target_y)
                device.delay(2.0)
                return True

            print(f"[Cảnh báo] Không tìm thấy '{text}'. Kích hoạt dò Index...")
            
            rows = []
            for elem in root.iter():
                from app_device.services.adb_core import Bounds
                b = Bounds.from_string(elem.get('bounds', ''))
                if b and 200 <= b.center_y <= 2500 and 80 <= (b.bottom - b.top) <= 300:
                    if elem.get('clickable') == 'true' or elem.tag == 'android.view.ViewGroup':
                        rows.append({'bounds': b, 'center_y': b.center_y})

            unique_rows = []
            rows.sort(key=lambda x: x['center_y'])
            for r in rows:
                if not unique_rows or abs(r['center_y'] - unique_rows[-1]['center_y']) > 50:
                    unique_rows.append(r)

            if len(unique_rows) >= index_1_based:
                target = unique_rows[index_1_based - 1]
                print(f"[Index Fallback] Bấm nhắm mắt dòng số {index_1_based} tại (X=500, Y={target['center_y']})")
                device.tap(500, target['center_y'])
                device.delay(2.0)
                return True
            else:
                print(f"Fallback Index thất bại: Cần dòng {index_1_based} nhưng đếm được {len(unique_rows)} dòng.")

        except Exception as e:
            print(f"Lỗi phân tích XML: {e}")
        
        device.swipe(500, 1600, 500, 600, duration_ms=500)
        device.delay(1.5)
        
    return False

def try_click_report_profile(device: ADBDevice) -> bool:
    timeout = 60
    start_time = time.time()
    
    while time.time() - start_time < timeout:
        xml = device.dump_xml()
        rows = get_clickable_rows_by_bounds(xml, min_y=180, max_y=1300, min_h=80, max_h=260)
        
        if not rows:
            device.delay(1)
            continue
            
        limit = min(5, len(rows))
        for i in range(limit):
            r = rows[i]
            device.tap(r['center_x'], r['center_y'])
            device.delay(1.5)
            
            xml2 = device.dump_xml()
            
            if is_find_more_friends_screen(device, xml2):
                print(f"Bấm nhầm vào Add friend (Dòng {i+1}), đang Back lại...")
                device.keyevent_back()
                device.delay(1)
                continue
                
            if is_report_screen(device, xml2):
                print(f"Đã tìm thấy màn hình Report chuẩn (Dòng {i+1})!")
                return True
                
            device.keyevent_back()
            device.delay(1)
            
        return False
    return False


def run_report(req_data: dict) -> dict:
    """Thực thi report, nhận đầu vào là dictionary từ Celery Task"""
    device_id = req_data.get('device_id')
    package_facebook = req_data.get('package_facebook', 'com.facebook.katana')
    mode = req_data.get('mode', 'POST')
    target_link = req_data.get('target', '').strip()
    reason_parent_req = req_data.get('reason_parent', 'Random')
    reason_child_req = req_data.get('reason_child', 'Random')

    device = ADBDevice(device_id, package_facebook)
    
    link = target_link
    if mode == "PROFILE_PAGE":
        if link.isdigit():
            link = f"fb://profile/{link}"
        elif not link.startswith("http") and not link.startswith("fb://"):
            link = f"fb://faceweb/f?href=https://www.facebook.com/{link}"
    else:
        if link.startswith("http"):
            link = f"fb://faceweb/f?href={link}"

    print(f"Đang report mode: {mode} | Link: {link}")
    if not device.goto_link(link):
        return {"success": False, "message": "Không thể gọi lệnh mở link Facebook."}
    
    device.delay(3) 
    
    more_search = [
        {"content-desc": "See more profile settings"}, {"content-desc": "profile settings"}, {"content-desc": "Profile settings"}, 
        {"content-desc": "Cài đặt trang cá nhân"}, {"text": "Cài đặt trang cá nhân"},
        {"content-desc": "More options for"}, {"content-desc": "Post menu"}, 
        {"content-desc": "Tùy chọn khác"}, {"content-desc": "More"}
    ]
    
    more_node = None
    for attempt in range(7):
        xml = device.dump_xml()
        nodes = device.get_nodes_with_bounds(xml, more_search, min_top=0, case_insensitive=True)
        if nodes:
            more_node = nodes[0]
            print(f"Đã thấy nút 3 chấm ở lần quét thứ {attempt+1}!")
            break
            
        print(f"Chưa thấy nút 3 chấm (Lần {attempt+1}/7). Đợi thêm 2.5s...")
        device.delay(2.5)
        
    if not more_node:
        return {"success": False, "message": "Không tìm thấy nút 3 chấm (More options/Post menu)."}
    
    device.tap(more_node[1].center_x, more_node[1].center_y)
    device.delay(2)
    
    if mode == "PROFILE_PAGE":
        print("Kích hoạt logic dò dẫm Report Profile...")
        if not try_click_report_profile(device):
            return {"success": False, "message": "Không tìm thấy nút Report Profile qua dò dẫm."}
            
        device.delay(1)
        xml = device.dump_xml()
        sth_rows = get_clickable_rows_by_bounds(xml, min_y=200, max_y=800, min_h=80, max_h=220)
        if sth_rows:
            device.tap(sth_rows[0]['center_x'], sth_rows[0]['center_y'])
            device.delay(2)
            
    else: 
        report_search = [
            {"text": "Report post"}, {"text": "Báo cáo bài viết"}, 
            {"text": "Report video"}, {"text": "Báo cáo video"},
            {"text": "Report photo"}, {"text": "Báo cáo ảnh"},
            {"text": "Report reel"}, {"text": "Báo cáo Reels"},
            {"text": "Report"}, {"text": "Báo cáo"}
        ]
        xml = device.dump_xml()
        nodes = device.get_nodes_containing_text(xml, "Report", case_insensitive=True)
        if not nodes:
            nodes = device.get_nodes_containing_text(xml, "Báo cáo", case_insensitive=True)
            
        if nodes:
            device.tap(nodes[0][1].center_x, nodes[0][1].center_y)
        else:
            return {"success": False, "message": "Không tìm thấy nút Report bài viết."}
            
    device.delay(2)
    
    chosen_parent = resolve_choice(reason_parent_req, PARENT_REASONS)
    parent_index = PARENT_REASONS.index(chosen_parent) + 1 if chosen_parent in PARENT_REASONS else 1
    
    if not try_select_reason_by_text_or_index(device, chosen_parent, parent_index):
        print(f"Cảnh báo: Không chọn được lý do cha ({chosen_parent}), tiếp tục chạy...")
        
    device.delay(1.5)
    
    chosen_child = None
    if chosen_parent in CHILD_REASONS and CHILD_REASONS[chosen_parent]:
        chosen_child = resolve_choice(reason_child_req, CHILD_REASONS[chosen_parent])
        child_index = CHILD_REASONS[chosen_parent].index(chosen_child) + 1
        
        if not try_select_reason_by_text_or_index(device, chosen_child, child_index):
            print(f"Cảnh báo: Không chọn được lý do con ({chosen_child}).")
            
    print("=======================================")
    print("Bắt đầu tìm nút Submit/Gửi ở bước cuối...")
    submit_success = False
    
    for attempt in range(3):
        device.delay(2.5)
        xml = device.dump_xml()
        
        submit_nodes = []
        for kw in ["Submit", "Gửi", "Done", "Xong"]:
            nodes = device.get_nodes_containing_text(xml, kw, case_insensitive=True)
            if nodes:
                for elem, b in nodes:
                    if b and b.center_y > 500:
                        submit_nodes.append((elem, b, kw))
                        
        if submit_nodes:
            target = sorted(submit_nodes, key=lambda x: x[1].center_y)[-1]
            print(f"[Thành công] Đã thấy nút '{target[2]}' tại (X={target[1].center_x}, Y={target[1].center_y})")
            device.tap(target[1].center_x, target[1].center_y)
            submit_success = True
            break
            
        print(f"Chưa thấy nút (Lần {attempt+1}/3), vuốt lên để lộ nút dưới đáy...")
        device.swipe(500, 1600, 500, 600, duration_ms=500)
        
    if submit_success:
        return {
            "success": True, 
            "message": "Đã bấm Submit report thành công!", 
            "parent_used": chosen_parent, 
            "child_used": chosen_child
        }
    else:
        print("[Thất bại] Không tìm thấy nút Submit/Gửi nào!")
        return {
            "success": False, 
            "message": "Không bấm được nút Submit/Gửi ở bước cuối.", 
            "parent_used": chosen_parent, 
            "child_used": chosen_child
        }