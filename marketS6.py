# created : 2025-10-27
# modified : 2025-10-27 함수 수정 (이름 변경, 주석 추가)
# modified : 2025-10-27 리포트 날짜와 파일명 날짜 비교 검증

import os
import re
import glob
import datetime
from collections import defaultdict
from bs4 import BeautifulSoup

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(SCRIPT_DIR, 'data')

# 특정일자 html파일만 읽기를 원할 경우 설정
TODAY_DATE = datetime.date.today()
START_DATE = None
END_DATE = None
# START_DATE = datetime.date(2025,10,1)
# END_DATE = datetime.date(2025,10,31)

# ✅ END_DATE 기준으로 파일명 결정 (없으면 TODAY_DATE 사용)
if 'END_DATE' in globals() and END_DATE:
    OUTPUT_FILENAME = f"증시요약_{END_DATE.strftime('%Y%m')}.md"
else:
    OUTPUT_FILENAME = f"증시요약_{TODAY_DATE.strftime('%Y%m')}.md"
# OUTPUT_FILENAME = f"증시요약_{TODAY_DATE.strftime('%Y%m')}.md"
OUTPUT_PATH_FILENAME = os.path.join(DATA_DIR, OUTPUT_FILENAME)


## 문자열 정규화
def normalize_reason(text: str) -> str:
    """사유 문자열 정규화: 공백 제거, 상한가/급등 제거"""
    text = re.sub(r'\s+', '', text)
    text = re.sub(r'(상한가|급등)', '', text)
    return text.strip()

## HTML 파일에서 데이터 추출 (종목명, 상승률, 사유)
def extract_data_from_html(report_file):
    # 호출된 날짜에 해당하는 리포트 파일 열기
    with open(report_file, 'r', encoding='euc-kr') as f:
        soup = BeautifulSoup(f, 'html.parser')
        
    # ✅ HTML 상단의 "일시" 추출
    html_date = None
    date_td = None

    # <strong>일시</strong>가 들어간 td를 찾아서 부모 td를 얻음
    strong_tag = soup.find('strong', string=re.compile('일시'))
    if strong_tag:
        parent_td = strong_tag.find_parent('td')
        if parent_td and parent_td.find_next_sibling('td'):
            date_td = parent_td.find_next_sibling('td')
            date_text = date_td.get_text(strip=True)
            m = re.search(r'(\d{4})년\s*(\d{1,2})월\s*(\d{1,2})일', date_text)
            if m:
                html_date = f"{int(m.group(1)):04d}{int(m.group(2)):02d}{int(m.group(3)):02d}"

    if not html_date:
        print(f"⚠️ HTML 파일에 '일시' 정보가 없습니다: {report_file}")
        return [], False

    # ✅ 파일명에서 날짜 추출
    file_match = re.search(r'(\d{8})', os.path.basename(report_file))
    file_date = file_match.group(1) if file_match else None

    # ✅ 날짜 검증
    if html_date and file_date and html_date != file_date:
        print(f"⚠️ 날짜 불일치: 파일명({file_date}) ↔ HTML({html_date})")
        return [], False
    elif not html_date:
        print(f"⚠️ HTML 파일에 '일시' 정보가 없습니다: {report_file}")
        return [], False
    else:
        print(f"✅ 날짜 확인 완료: {file_date}")

    rows = []
    for tr in soup.select('table.tbl tr'):
        tds = tr.find_all('td')
        if len(tds) < 3:
            continue
        stock_info = tds[0].get_text(" ", strip=True)
        
        td_lines = [line.strip() for line in tds[0].stripped_strings]
        if len(td_lines) < 4:
            continue
        
        stock_name = td_lines[0]            # 1️⃣ 종목명
        # stock_name = re.sub(r'\(.*?\)', '', tds[0].get_text().split()[0]).strip()
        stock_code = td_lines[1]            # 2️⃣ (종목코드)
        price = td_lines[2]                 # 3️⃣ 가격

        rate_text = td_lines[3]             # 4️⃣ (+상승률%)

        m = re.search(r'\+([\d\.]+)%', stock_info)
        if not m:
            continue
        rate = float(m.group(1))
        
        
        reason = tds[2].get_text(" ", strip=True)

        rows.append({
            '종목명': stock_name,
            '상승률': rate,
            '사유': reason
        })
    return rows, True

## 증시요약 리포트 처리
def summarize_market_report(start_date=None, end_date=None):
    """15% 이상 + 동일 사유 3개 이상 테마 및 전체 상승 종목 출력"""
    if start_date is None:
        start_date = TODAY_DATE
    if end_date is None:
        end_date = TODAY_DATE
        
    # ✅ END_DATE가 오늘보다 미래면, 오늘로 수정
    today = datetime.date.today()
    if end_date > today:
        print(f"⚠️ 종료일({end_date})이 오늘({today})보다 이후입니다. → 오늘 날짜로 조정합니다.")
        end_date = today

    if not os.path.exists(DATA_DIR):
        print(f"⚠️ 데이터 폴더가 없습니다: {DATA_DIR}")
        return

    # start_str = start_date.strftime('%Y%m%d')
    # end_str = end_date.strftime('%Y%m%d')

    all_files = glob.glob(os.path.join(DATA_DIR, '증시요약*.html'))
    all_files = [f for f in all_files if re.search(r'\d{8}', f)]
    all_files.sort()

    lines = []

    # 날짜 범위 전체 순회
    date_cursor = start_date
    while date_cursor <= end_date:
        fdate = date_cursor.strftime('%Y%m%d')
        weekday = ["월", "화", "수", "목", "금", "토", "일"][date_cursor.weekday()]
        
        # ✅ 주말(토, 일) 스킵
        weekday_idx = date_cursor.weekday()  # 0=월 ~ 6=일
        if weekday_idx in [5, 6]:
            date_cursor += datetime.timedelta(days=1)
            continue

        # 날짜 헤더 출력
        header_line = f"\n📅 증시요약 {date_cursor} ({weekday})\n"
        print(header_line)
        lines.append(header_line)

        # 해당 날짜 HTML 파일 확인
        matched_files = [f for f in all_files if fdate in f]

        if not matched_files:
            msg = "⚠️ 해당 날짜의 HTML 파일이 존재하지 않습니다."
            print(msg)
            lines.append(msg + "\n")
            date_cursor += datetime.timedelta(days=1)
            continue

        # 파일 처리
        file = matched_files[0]
        rows, valid_date = extract_data_from_html(file)

        # ✅ 날짜 불일치 또는 일시 누락 시 스킵
        if not valid_date:
            msg = "⚠️ HTML 파일의 날짜 정보가 맞지 않아 스킵됩니다."
            print(msg)
            lines.append(msg + "\n")
            date_cursor += datetime.timedelta(days=1)
            continue

        if not rows:
            msg = "⚠️ HTML 파일에 데이터가 없습니다."
            print(msg)
            lines.append(msg + "\n")
            date_cursor += datetime.timedelta(days=1)
            continue

        # 15% 이상만 필터링
        rows = [r for r in rows if r['상승률'] >= 15.0]

        # 사유 정규화 후 그룹화
        grouped = defaultdict(list)
        for r in rows:
            key = normalize_reason(r['사유'])
            grouped[key].append(r)

        # # 날짜 헤더
        # header_line = f"\n📅 증시요약 {date_cursor} ({weekday})\n"
        # print(header_line)
        # lines.append(header_line)

        # [테마주] 섹션
        print("\n[ 테마주 ]")
        lines.append("\n[ 테마주 ]")
        found_theme = False

        for reason_key, items in grouped.items():
            if len(items) >= 3:
                found_theme = True
                representative_reason = items[0]['사유']
                lines.append(f"\n{representative_reason}")
                print(f"\n{representative_reason}")
                for s in sorted(items, key=lambda x: x['상승률'], reverse=True):
                    line_text = f"- {s['종목명']} (+{s['상승률']}%)"
                    print(line_text)
                    lines.append(line_text)

        if not found_theme:
            print("없음.")
            lines.append("없음.\n")

        # 📊 15% 이상 상승 종목 (사유순)
        if rows:
            print("\n📊 [ 15% 이상 상승 ] (사유순)")
            lines.append("\n📊 [ 15% 이상 상승 ] (사유순)\n")
            sorted_rows = sorted(rows, key=lambda x: x['사유'])
            for r in sorted_rows:
                text_line = f"- {r['종목명']} (+{r['상승률']}%) — {r['사유']}"
                print(text_line)
                lines.append(text_line)
        else:
            print("\n📊 15% 이상 상승 종목 (사유순)\n없음.")
            lines.append("\n📊 15% 이상 상승 종목 (사유순)\n없음.\n")
            
        # ✅ 정상 처리된 경우 날짜 하루 증가
        date_cursor += datetime.timedelta(days=1)

    
    # ✅ 결과 저장 (누적)
    
    run_time = datetime.datetime.now().strftime("%Y-%m-%d %a %H:%M:%S")    # 실행 시각 기록 추가
    lines.insert(0, f"")    # 시작 줄바꿈
    lines.insert(0, f"#######################################################################")
    lines.insert(0, f"🕒 [ 증시요약 ] marketS6.py ( {run_time} )")
    lines.insert(0, f"#######################################################################")
    lines.insert(0, f"")
    
    lines.append(f"")    # 마지막 줄바꿈
    lines.append(f"#######################################################################")        # 마지막 줄바꿈
    lines.append(f"")    # 마지막 줄바꿈
    
    with open(OUTPUT_PATH_FILENAME, "a", encoding="utf-8") as f:
        f.write("\n".join(lines))
        f.write("\n")

    print(f"\n✅ 결과가 저장되었습니다: {OUTPUT_PATH_FILENAME}")
    
    # # while구문에서 다음 날짜로 지정
    # date_cursor += datetime.timedelta(days=1)

# 실행 예시
if __name__ == "__main__":

    # ✅ START_DATE, END_DATE가 None이면 오늘 날짜로 자동 설정
    if 'START_DATE' not in globals() or START_DATE is None:
        START_DATE = TODAY_DATE
        print(f"✅ START_DATE 지정되지 않아, 오늘 날짜({START_DATE})로 설정되었습니다.")

    if 'END_DATE' not in globals() or END_DATE is None:
        END_DATE = TODAY_DATE
        print(f"✅ END_DATE가 지정되지 않아, 오늘 날짜({END_DATE})로 설정되었습니다.")
    summarize_market_report(START_DATE, END_DATE)
