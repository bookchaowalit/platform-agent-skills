# Thai: writing that does not read as AI or translation

Thai text written by a model usually reads as translated from English: long
chains joined by ซึ่ง, verbs wrapped in ทำการ or มีการ, passive ได้รับการ and
English punctuation. Fix the sentence, not just the word.

## Chatbot leftovers (always remove)

| Pattern | Do instead |
|---|---|
| หวังว่าข้อมูลนี้จะเป็นประโยชน์, หวังว่าข้อเสนอ/เอกสาร/รายงานฉบับนี้จะเป็นประโยชน์ (or จะช่วย...), หวังเป็นอย่างยิ่งว่า..., ขอให้ข้อมูลนี้เป็นประโยชน์ | Delete. An ordinary hope stays: หวังว่าข้อเสนอนี้จะได้รับการพิจารณา. |
| หากมีคำถามเพิ่มเติมสามารถสอบถามได้ | Delete, or give the real contact and deadline. |
| ยินดีให้ความช่วยเหลือ, พร้อมให้ความช่วยเหลือ | Delete. |
| แน่นอนครับ! / ได้เลยค่ะ! at the start | Start with the content. |
| คำถามที่ดีมาก | Delete. |
| ในฐานะ AI / ในฐานะผู้ช่วย | Delete. |

## Stock openings and phrases

| Pattern | Do instead |
|---|---|
| ในยุคปัจจุบันที่..., ในยุคดิจิทัล, ในโลกที่เปลี่ยนแปลงอย่างรวดเร็ว | Delete and start with the point. |
| ในบทความนี้จะพาไปรู้จัก..., มาเจาะลึก... | Start with the first fact. |
| ไม่ใช่แค่...แต่ยัง... | Say the thing that matters, once. |
| ยกระดับ...ไปอีกขั้น, ปลดล็อกศักยภาพ, ก้าวข้ามขีดจำกัด | Give the measured change: เร็วขึ้น 30%. |
| ไร้รอยต่อ | Say what got easier and by how much. |
| เป็นกุญแจสำคัญ, เป็นหัวใจสำคัญ, ถือเป็นสิ่งสำคัญ | Say why it matters. |
| ที่น่าสนใจคือ | Delete; say the interesting thing. |
| โดยสรุป, กล่าวโดยสรุป at the end | End with the next step instead. |

Words that are fine once and tiring when repeated (the checker flags three or
more uses): อย่างมีประสิทธิภาพ, อย่างยั่งยืน, ยกระดับ, ขับเคลื่อน, เสริมสร้าง,
ครอบคลุม, ตอบโจทย์, มุ่งมั่น, นอกจากนี้, อย่างไรก็ตาม, ทั้งนี้, ถือเป็น,
สิ่งสำคัญ, อย่างต่อเนื่อง, ศักยภาพ, นวัตกรรม.

## Translated grammar

| Pattern | Example fix |
|---|---|
| ทำการ + verb | ทำการตรวจสอบ → ตรวจสอบ |
| มีการ + verb | มีการปรับปรุงระบบ → ทีมปรับระบบ |
| ได้รับการ + verb | ได้รับการอนุมัติ → ผู้จัดการอนุมัติแล้ว |
| ถูก + verb, many times | Name who did it. |
| ซึ่ง, many times in one paragraph | Split into two sentences. |
| ในการที่จะ | เพื่อ |
| การ...ของ...ของ... chains | Turn the noun back into a verb with a subject. |

## Punctuation and particles

- No comma before และ or หรือ: write "ก ข และ ค", not "ก, ข, และ ค".
- Thai sentences are separated by a space, not a comma or a dash. Avoid the
  long dash (—) inside Thai sentences.
- No exclamation marks in work documents.
- One politeness particle for the whole document (ครับ or ค่ะ), or none in a
  formal document.
- Use Thai digits or Arabic digits consistently; dates as 18 พ.ย. 2569 or
  2026-11-18, the same way throughout.

## Before and after

Before:

> ในยุคดิจิทัลที่ทุกอย่างเปลี่ยนแปลงอย่างรวดเร็ว ทีมงานได้ทำการตรวจสอบระบบ
> ซึ่งส่งผลให้มีการปรับปรุงกระบวนการ, และระบบได้รับการพัฒนาอย่างมีประสิทธิภาพ

After:

> ทีมตรวจระบบสำรองข้อมูลครบทุกเครื่องเมื่อ 18 พ.ย. แล้วแก้ขั้นตอนกู้คืน
> ตอนนี้กู้คืนเสร็จใน 42 นาที จากเดิม 70 นาที
