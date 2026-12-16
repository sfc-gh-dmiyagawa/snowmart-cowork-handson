"""sql/part3_agent.sql のエージェント定義に skills を足して、sql/part6_skills.sql の ALTER AGENT 文を作る。

Part 3 の指示やツールを変えたら、このスクリプトを実行して Part 6 をそろえる。
python3 tools/sync_part6.py [--stage]   # --stage は GitHub に上げる前の検証用（ステージ参照にする）
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PART3 = os.path.join(ROOT, "sql", "part3_agent.sql")
PART6_TEMPLATE = os.path.join(ROOT, "sql", "part6_skills.sql")

GIT_SKILLS = """skills:
  - name: snowmart-ringi
    source:
      type: GIT_INTEGRATION
      path: "@SNOWMART_COWORK_DB.SNOWMART.SNOWMART_COWORK_REPO/branches/main/skills/snowmart-ringi"
"""
STAGE_SKILLS = """skills:
  - name: snowmart-ringi
    source:
      type: STAGE
      path: "@SNOWMART_COWORK_DB.SNOWMART.SKILLS_STAGE/skills/snowmart-ringi"
"""


def agent_spec():
    sql = open(PART3, encoding="utf-8").read()
    m = re.search(r"FROM SPECIFICATION\n\$\$\n(.*?)\n\$\$;", sql, re.S)
    return m.group(1).rstrip() + "\n"


def render(stage=False):
    spec = agent_spec() + "\n" + (STAGE_SKILLS if stage else GIT_SKILLS)
    tpl = open(PART6_TEMPLATE, encoding="utf-8").read()
    start = tpl.index("ALTER AGENT SNOWMART_AGENT MODIFY LIVE VERSION SET SPECIFICATION = $$\n")
    end = tpl.index("$$;", start)
    head = tpl[:start] + "ALTER AGENT SNOWMART_AGENT MODIFY LIVE VERSION SET SPECIFICATION = $$\n"
    return head + spec + tpl[end:]


if __name__ == "__main__":
    stage = "--stage" in sys.argv
    out = render(stage)
    if stage:
        path = "/tmp/part6_stage.sql"
        out = out.replace("ALTER GIT REPOSITORY SNOWMART_COWORK_REPO FETCH;\nLS @SNOWMART_COWORK_REPO/branches/main/skills/ PATTERN = '.*SKILL[.]md';",
                          "CREATE STAGE IF NOT EXISTS SKILLS_STAGE;\n"
                          f"PUT 'file://{ROOT}/skills/snowmart-ringi/*' @SKILLS_STAGE/skills/snowmart-ringi/ AUTO_COMPRESS = FALSE OVERWRITE = TRUE;\n"
                          "LS @SKILLS_STAGE;")
        out = re.sub(r"GRANT USAGE ON INTEGRATION .*?\nGRANT READ ON GIT REPOSITORY .*?\n",
                     "GRANT READ ON STAGE SKILLS_STAGE TO ROLE SNOWMART_VIEWER;\n", out, flags=re.S)
    else:
        path = PART6_TEMPLATE
    open(path, "w", encoding="utf-8").write(out)
    print("wrote", path)
