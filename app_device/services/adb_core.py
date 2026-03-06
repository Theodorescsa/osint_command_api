# app_device/services/adb_core.py
import re
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
from xml.etree import ElementTree as ET

from django.conf import settings

@dataclass
class Bounds:
    """Bounds [left, top, right, bottom] từ attribute bounds của node Android."""
    left: int
    top: int
    right: int
    bottom: int

    @classmethod
    def from_string(cls, s: str) -> Optional["Bounds"]:
        if not s or "]" not in s:
            return None
        m = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", s.strip())
        if not m:
            return None
        return cls(
            left=int(m.group(1)),
            top=int(m.group(2)),
            right=int(m.group(3)),
            bottom=int(m.group(4)),
        )

    @property
    def center_x(self) -> int:
        return (self.left + self.right) // 2

    @property
    def center_y(self) -> int:
        return (self.top + self.bottom) // 2


def _adb(*args: str, device_id: Optional[str] = None) -> tuple[str, str, int]:
    """Chạy lệnh adb. Nếu device_id thì dùng -s device_id."""
    # Lấy ADB_PATH từ settings.py, nếu chưa cấu hình thì mặc định là 'adb'
    adb_path = getattr(settings, 'ADB_PATH', 'adb')
    cmd = [adb_path]
    if device_id:
        cmd.extend(["-s", device_id])
    cmd.extend(args)
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=60,
        encoding="utf-8",
        errors="replace",
    )
    return (proc.stdout or "", proc.stderr or "", proc.returncode or 0)


class ADBDevice:
    """Wrapper ADB cho 1 thiết bị - tương đương các thao tác Device trong C#."""

    def __init__(self, device_id: str, package_facebook: str = "com.facebook.katana"):
        self.device_id = device_id
        self.package_facebook = package_facebook
        # Lấy TEMP_DIR từ settings.py
        temp_dir_path = getattr(settings, 'TEMP_DIR', '/tmp')
        self._temp_dir = Path(temp_dir_path)
        self._temp_dir.mkdir(parents=True, exist_ok=True)

    def _dump_path(self) -> Path:
        return self._temp_dir / f"dump_{self.device_id.replace(':', '_')}.xml"

    def _extract_xml_from_dump_output(self, raw: str) -> str:
        if not raw or not raw.strip():
            return ""
        raw = raw.strip()
        for start in ("<?xml", "<hierarchy"):
            idx = raw.find(start)
            if idx >= 0:
                return raw[idx:].strip()
        return raw

    def wake_and_show(self, bring_app_to_front: bool = False) -> None:
        _adb("shell", "settings", "put", "global", "stay_on_while_plugged_in", "7", device_id=self.device_id)
        _adb("shell", "input", "keyevent", "224", device_id=self.device_id)
        self.delay(0.5)
        
        if not bring_app_to_front:
            self.delay(0.5)
            return

        out, _, _ = _adb("shell", "dumpsys", "window", "windows", device_id=self.device_id)
        if self.package_facebook in out and "mCurrentFocus" in out:
            print("Facebook is already in foreground. Skipping launch.")
            self.delay(0.5)
            return

        print("Bringing Facebook to front...")
        _adb("shell", "monkey", "-p", self.package_facebook, "-c", "android.intent.category.LAUNCHER", "1", device_id=self.device_id)
        self.delay(2.5)

    def dump_xml(self) -> str:
        self.wake_and_show(bring_app_to_front=False)
        _adb("shell", "killall", "uiautomator", device_id=self.device_id)
        _adb("shell", "pkill", "-f", "uiautomator", device_id=self.device_id)
        self.delay(0.5) 
        
        remote_path = "/sdcard/window_dump.xml"
        local_path = self._dump_path() 
        
        _adb("shell", "rm", remote_path, device_id=self.device_id)
        _, _, code_dump = _adb("shell", "uiautomator", "dump", remote_path, device_id=self.device_id)
        
        if code_dump == 0:
            if local_path.exists():
                local_path.unlink()
                
            _, _, code_pull = _adb("pull", remote_path, str(local_path), device_id=self.device_id)
            
            if code_pull == 0 and local_path.exists():
                try:
                    with open(local_path, "r", encoding="utf-8") as f:
                        xml_data = f.read()
                        
                    local_path.unlink()
                    
                    if ('text="•"' in xml_data) and len(xml_data) < 3000:
                        print("Phát hiện màn hình vẫn dính overlay, đang vuốt để gỡ...")
                        self.swipe(500, 1000, 500, 800, duration_ms=300)
                        self.delay(1)
                        return ""
                        
                    return self._extract_xml_from_dump_output(xml_data)
                except Exception as e:
                    print(f"Lỗi đọc file XML local: {e}")
                    return ""
        return ""

    def tap(self, x: int, y: int) -> bool:
        _, _, code = _adb("shell", "input", "tap", str(x), str(y), device_id=self.device_id)
        return code == 0

    def input_text(self, text: str) -> bool:
        escaped = text.replace(" ", "%s").replace("&", "\\&").replace("'", "\\'")
        _, _, code = _adb("shell", "input", "text", escaped, device_id=self.device_id)
        return code == 0

    def swipe(self, x1: int, y1: int, x2: int, y2: int, duration_ms: int = 500) -> bool:
        _, _, code = _adb(
            "shell", "input", "swipe", 
            str(x1), str(y1), str(x2), str(y2), str(duration_ms), 
            device_id=self.device_id
        )
        return code == 0

    def keyevent_back(self) -> bool:
        _, _, code = _adb("shell", "input", "keyevent", "4", device_id=self.device_id)
        return code == 0

    def delay(self, seconds: float) -> None:
        time.sleep(seconds)

    def delay_random(self, low: float, high: float) -> None:
        import random
        time.sleep(random.uniform(low, high))

    @staticmethod
    def _get_attr(node: ET.Element, name: str, default: str = "") -> str:
        return node.attrib.get(name, default)

    def get_nodes_with_bounds(
        self,
        xml: str,
        search_list: list[dict],
        min_top: int = 0,
        case_insensitive: bool = False,
    ) -> list[tuple[ET.Element, Bounds]]:
        if not xml.strip():
            return []
        try:
            root = ET.fromstring(xml)
        except ET.ParseError:
            return []
        out = []
        for elem in root.iter():
            bounds_str = elem.attrib.get("bounds", "")
            b = Bounds.from_string(bounds_str)
            if not b or b.top < min_top:
                continue
            for pred in search_list:
                match = True
                for attr, value in pred.items():
                    if not value:
                        continue
                    actual = elem.attrib.get(attr, "")
                    if case_insensitive:
                        if value.lower() not in actual.lower():
                            match = False
                            break
                    else:
                        if value not in actual:
                            match = False
                            break
                if match:
                    out.append((elem, b))
                    break
        return out

    def exist_node(self, xml: str, search_list: list[dict]) -> bool:
        return len(self.get_nodes_with_bounds(xml, search_list, min_top=-999999)) > 0

    def get_nodes_containing_text(
        self,
        xml: str,
        substring: str,
        min_top: int = 0,
        case_insensitive: bool = True,
        use_parent_bounds: bool = True,
    ) -> list[tuple[ET.Element, Bounds]]:
        if not xml.strip():
            return []
        try:
            root = ET.fromstring(xml)
        except ET.ParseError:
            return []
        sub = substring.lower() if case_insensitive else substring

        parent_map: dict[ET.Element, ET.Element] = {}
        for elem in root.iter():
            for child in elem:
                parent_map[child] = elem

        def get_bounds(elem: ET.Element) -> Optional[Bounds]:
            b = Bounds.from_string(elem.attrib.get("bounds", ""))
            if b:
                return b
            if not use_parent_bounds:
                return None
            current = elem
            while current in parent_map:
                current = parent_map[current]
                b = Bounds.from_string(current.attrib.get("bounds", ""))
                if b:
                    return b
            return None

        def node_text_contains(elem: ET.Element) -> bool:
            t = elem.attrib.get("text", "") or ""
            c = elem.attrib.get("content-desc", "") or ""
            rid = elem.attrib.get("resource-id", "") or ""
            s = (t + " " + c + " " + rid).strip()
            if case_insensitive:
                s, sub_check = s.lower(), sub
            else:
                sub_check = substring
            return sub_check in s

        out = []
        seen_bounds: set[tuple[int, int, int, int]] = set()
        for elem in root.iter():
            if not node_text_contains(elem):
                continue
            b = get_bounds(elem)
            if not b or b.top < min_top:
                continue
            key = (b.left, b.top, b.right, b.bottom)
            if key in seen_bounds:
                continue
            seen_bounds.add(key)
            out.append((elem, b))
            
        for elem in root.iter():
            if node_text_contains(elem):
                continue
            if not any(node_text_contains(child) for child in elem):
                continue
            b = get_bounds(elem)
            if not b or b.top < min_top:
                continue
            key = (b.left, b.top, b.right, b.bottom)
            if key in seen_bounds:
                continue
            seen_bounds.add(key)
            out.append((elem, b))
        return out

    def get_screen_bounds_from_xml(self, xml: str) -> Optional[tuple[int, int]]:
        if not xml or not xml.strip():
            return None
        try:
            root = ET.fromstring(xml)
        except ET.ParseError:
            return None
        b = Bounds.from_string(root.attrib.get("bounds", ""))
        if b:
            return (b.right - b.left, b.bottom - b.top)
        for elem in root.iter():
            b = Bounds.from_string(elem.attrib.get("bounds", ""))
            if b and (b.right - b.left) > 200 and (b.bottom - b.top) > 200:
                return (b.right - b.left, b.bottom - b.top)
        return None

    def exist_node_any(self, xml: str, texts: list[str], content_descs: list[str]) -> bool:
        if not xml or not xml.strip():
            return False
        try:
            root = ET.fromstring(xml)
        except ET.ParseError:
            return False
        for elem in root.iter():
            t = elem.attrib.get("text", "")
            c = elem.attrib.get("content-desc", "")
            for tt in texts:
                if tt in t or tt in c:
                    return True
            for cc in content_descs:
                if cc in t or cc in c:
                    return True
        return False

    def detect_screen(self, xml: str) -> str:
        if not xml or not xml.strip():
            return ""
        if "We suspect automated behavior" in xml or "automated behavior" in xml.lower():
            return "FB_BLOCKED"
        if "You can't comment on this post" in xml or "can't comment" in xml.lower():
            return "FB_CANT_COMMENT"
        if "Something went wrong" in xml:
            return "FB_POPUP"
        if "Open the comment sheet" in xml or ("Reply to " in xml and "Send message" in xml):
            return "FB_STORY"
            
        write_comment = (
            "Write a comment" in xml or "Write a comment…" in xml
            or "Viết bình luận" in xml or "Viết bình luận…" in xml
        )
        if write_comment and (
            "Comment input box" in xml or "Live" in xml or "livestream" in xml.lower()
        ):
            return "FB_LIVESTREAM"
        if write_comment and "Open the comment sheet" not in xml:
            return "FB_LIVESTREAM"

        post_markers = [
            "Comment Button", "Answer Button", "Comment", "Answer",
            "Write a public comment", "composerInput",
            "Bình luận", "Trả lời", "Viết bình luận", "Comment",
        ]
        if any(m in xml for m in post_markers):
            return "FB_POST"

        if "android.widget.EditText" in xml or "EditText" in xml:
            if "Write" in xml or "Comment" in xml or "bình luận" in xml.lower() or "Send" in xml or "Gửi" in xml:
                return "FB_POST"

        if "facebook" in xml.lower() or "com.facebook" in xml or len(xml) > 500:
            return "FB_POST"

        return "FB_POST"

    def tap_center_first(self, xml: str, search_list: list[dict], min_top: int = 0) -> bool:
        nodes = self.get_nodes_with_bounds(xml, search_list, min_top=min_top)
        if not nodes:
            return False
        _, bounds = nodes[0]
        return self.tap(bounds.center_x, bounds.center_y)
        
    def goto_link(self, url: str) -> bool:
        self.wake_and_show(bring_app_to_front=True)
        max_again = 3
        
        while max_again > 0:
            max_again -= 1
            print(f"Đang mở link: {url} (Còn lại {max_again} lần thử)")

            _adb(
                "shell", "am", "start",
                "-a", "android.intent.action.VIEW",
                "-d", url,
                "-f", "0x24000000",
                self.package_facebook,
                device_id=self.device_id
            )

            self.delay(3.0)
            xml = self.dump_xml()
            xml_lower = xml.lower()
            
            if xml and ('text="•"' in xml) and len(xml) < 3000:
                print("Phát hiện màn hình kẹt Loading tàng hình. Spam lại lệnh mở link...")
                self.keyevent_back() 
                self.delay(1)
                continue 

            if "we suspect automated behavior" in xml_lower or "account has been disabled" in xml_lower:
                print("Phát hiện tài khoản bị block/checkpoint!")
                return False

            if "something went wrong" in xml_lower or "đã xảy ra lỗi" in xml_lower:
                print("Bị vướng Popup Something went wrong, đang thử lại...")
                self.keyevent_back() 
                self.delay(1)
                continue
                
            if "session expired" in xml_lower or "phiên đã hết hạn" in xml_lower:
                print("Phát hiện Session Expired, đang thử lại...")
                continue
                
            if "content isn't available right now" in xml_lower or "không khả dụng" in xml_lower or "this listing no longer exists" in xml_lower:
                print("Link không khả dụng hoặc đã bị xóa!")
                return False

            if "fb://page/" in url and "invite_friends_to_like_page" not in url:
                self.delay(3.0)
                for _ in range(5):
                    xml_page = self.dump_xml()
                    page_elements = [
                        "Profile photo", "Profile Picture", "Create Action Button", 
                        "Follow", "page cover photo", "Theo dõi", "Ảnh bìa"
                    ]
                    if self.exist_node_any(xml_page, page_elements, page_elements):
                        break 
                    else:
                        self.swipe(500, 1500, 500, 500, duration_ms=500)
                        self.delay(1)

            return True

        return False