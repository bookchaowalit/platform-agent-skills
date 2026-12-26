# Report template

Use one language for the whole report. Replace the text in `<...>`. Leave out no section: write "none" or
"ไม่มี" instead.

## ภาษาไทย

```markdown
# รายงานตรวจแอป <ชื่อแอป>

ตรวจเมื่อ <วันที่> · โค้ดรุ่น <commit> · อนุญาตโดย <ชื่อ ตำแหน่ง วันที่>

## สรุป
<เปิดใช้ได้ / เปิดได้หลังแก้ข้อ ... / ยังไม่ควรเปิด> เพราะ <เหตุผลหนึ่งประโยค>

สิ่งที่ต้องแก้ก่อน (ไม่เกิน 5 ข้อ เรียงตามลำดับที่ควรทำ)
1. <แก้อะไร> — <ถ้าไม่แก้จะเกิดอะไร>

## สิ่งที่พบ
### 1. <ชื่อสั้น> · <วิกฤต / สูง / กลาง / ต่ำ>
- เกิดอะไรขึ้นได้: <ใครทำอะไรได้>
- หลักฐาน: <ไฟล์:บรรทัด หรือการตั้งค่า ไม่ใส่ค่าความลับ>
- วิธีแก้: <ขั้นตอน>
- ตรวจว่าแก้แล้วอย่างไร: <วิธีเช็ก>
- ความมั่นใจ: <ยืนยันแล้ว / น่าสงสัย ต้องตรวจเพิ่ม>

## สิ่งที่ดีอยู่แล้ว
- <ข้อที่ตรวจแล้วผ่าน พร้อมหลักฐาน>

## สิ่งที่ไม่ได้ตรวจ
- <เรื่อง> — <เหตุผล>

## ข้อจำกัด
ตรวจจากโค้ดรุ่นข้างต้นและสิ่งที่เจ้าของแอปแสดงให้ดูเท่านั้น ไม่ใช่การทดสอบเจาะระบบ
การตรวจครั้งเดียวไม่พบทุกปัญหา และโค้ดที่แก้หลังจากนี้ไม่อยู่ในรายงาน
```

## English

```markdown
# App review: <app name>

Reviewed <date> · code version <commit> · permission from <name, role, date>

## Summary
<Ready / Ready after fixing ... / Not ready to open>, because <one sentence>.

Fix first (at most five, in the order to do them)
1. <What to fix> — <what happens if it is left>

## Findings
### 1. <Short name> · <Critical / High / Medium / Low>
- What can happen: <who can do what>
- Proof: <file:line or setting, never the secret value>
- Fix: <steps>
- How to check the fix: <check>
- Confidence: <confirmed / suspected, needs more checking>

## Already good
- <What was checked and passed, with proof>

## Not checked
- <Subject> — <reason>

## Limits
This review covers the code version above and what the owner showed us. It is not a penetration test. One
review does not find every fault, and later code changes are not covered.
```
