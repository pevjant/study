"""Candidate files and requirements. Judge runs separately, never copied into model workspaces."""

REPAIR='''from datetime import datetime, timedelta


def minutes(rows, person, monday):
    end = monday + timedelta(days=7)
    total = 0
    seen = set()
    for r in rows:
        day = datetime.fromisoformat(r['started']).date()
        if r['who'] == person and monday <= day < end and r['id'] not in seen:
            seen.add(r['id'])
            total += r['seconds'] // 60
    return total
'''
PUBLIC_REPAIR='''from datetime import date
from worklog import minutes
r=dict(id='a', revision=1, who='kim', started='2026-11-22T16:00:00+00:00', seconds=3600, deleted=False)
assert minutes([r], 'kim', date(2026,11,23)) == 60
print('public example passed')
'''
FIX='''당신은 이 저장소 담당자다. worklog.py의 minutes(rows, person, monday)를 직접 수정하고 공개 예제를 실행하라. 표준 라이브러리만 사용. 행 순서는 신뢰할 수 없다. 먼저 ID별로 revision이 가장 큰 원본을 전체 입력에서 단 한 번 선택한다. 동일 ID·동일 revision은 동일 내용이다. 삭제, 대상 작성자, 시작시각은 최신본에서만 판단한다. started는 오프셋을 포함하는 ISO 시각이고, 해당 KST 월요일 00:00부터 다음 월요일 00:00 전까지 포함한다. 선택된 seconds를 모두 더한 뒤 정수 분으로 한 번만 내림하라. 빈 입력을 지원하며 입력은 변경하지 마라. 기존 API와 public_check.py는 유지하라. 최종 답은 한국어 2문장 이내.'''
BUILD='''이 저장소에 dispatch.py를 구현하고 공개 예제를 직접 실행하라. Python 표준 라이브러리만 사용. schedule(jobs, slots)는 각 작업 ID를 (시작, 종료) 정수 시각에 대응시키는 dict를 반환한다. jobs는 (id, duration, dependencies) 튜플 목록이다. id는 고유 문자열, duration은 양의 정수, dependencies는 선행 ID들의 목록이다. 0시부터 시작하며 작업은 중단하지 않는다. 한 시각에 끝나는 작업을 전부 반영한 다음, 빈 슬롯마다 지금 준비된 작업 중 ID 사전순으로 시작한다. 미래 작업을 위해 슬롯을 비우지 않는다. 선행 ID 누락, 순환(독립적인 정상 부분이 있어도), slots < 1이면 ValueError. 빈 목록도 지원한다. 입력을 변경하지 말고 public_check.py는 변경하지 마라. 최종 답은 한국어 2문장 이내.'''
PUBLIC_BUILD='''from dispatch import schedule
j=[('c',1,['a']),('a',3,[]),('b',1,[])]
assert schedule(j,2)=={'a':(0,3),'b':(0,1),'c':(3,4)}
print('public example passed')
'''
# 개인 주간보고(personal) 과제는 입력 데이터를 공개하지 않아 여기서 뺐다. 결과 문서에는 점수만 남아 있다.
CASES={'repair':(FIX,{'worklog.py':REPAIR,'public_check.py':PUBLIC_REPAIR}),'build':(BUILD,{'public_check.py':PUBLIC_BUILD})}
