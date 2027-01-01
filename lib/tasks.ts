// One name for each task, in both languages. The pages Loops and Mac schedule take the names from here.
export type Two = [string, string];
export const TASK: Record<string, { name: Two; what: Two; end: Two }> = {
  loops: { name: ["Improvement loop", "改进循环"], what: ["Takes the largest gap, tries every known way, tests, keeps or refuses, applies it, measures again", "挑最大的差距，把已知的办法逐个试一遍，检验，留下或拒绝，应用，再测量"], end: ["when every goal is at 100 percent", "所有目标都到 100% 时"] },
  asks: { name: ["Tables and asks", "全部数据表与要求"], what: ["Builds the tables of all weapon programs again and measures every ask by code", "重新生成所有武器项目的数据表，用代码检查每一项要求"], end: ["when every goal is at 100 percent", "所有目标都到 100% 时"] },
  mind: { name: ["Lessons from the money files", "从资金数据中学习"], what: ["Learns rules and tests them on cases it has not seen", "自己学规则，再用没见过的数据检验"], end: ["no end date", "没有结束日期"] },
  ideas: { name: ["Own ideas", "自己的想法"], what: ["Looks for new joins and new kinds of paper", "寻找新的数据关联和新的文件种类"], end: ["no end date", "没有结束日期"] },
  follow: { name: ["Following the money", "跟踪资金"], what: ["Follows one program through budget books, accounts and contracts", "沿预算书、账户和合同跟踪一个项目"], end: ["when every program is followed", "每个项目都跟踪完时"] },
  missions: { name: ["Missions it chooses", "自己选的任务"], what: ["Works on the problem that brings the most", "做收益最大的问题"], end: ["when no problem is left", "没有问题时"] },
  scout: { name: ["Search for new sources", "寻找新来源"], what: ["Asks Data.gov, the Federal Register and official pages for data that is missing", "向 Data.gov、联邦公报和官方网页寻找缺少的数据"], end: ["no end date", "没有结束日期"] },
  news: { name: ["Contract announcements", "合同公告"], what: ["Reads the daily announcements into tables", "把每天的公告读成数据表"], end: ["no end date", "没有结束日期"] },
  engine: { name: ["Changes to its own code", "修改自己的代码"], what: ["Proposes a change and puts it through seven gates (page Evolution)", "提出改动，再过七道关（见“自我进化”页）"], end: ["no end date", "没有结束日期"] },
  tune: { name: ["The search improves itself", "检索自我改进"], what: ["Every afternoon it tries one other way of finding the text on practice questions. Only what sealed questions confirm is switched on, and it is taken back when it does not hold", "每天下午在练习题上试一种新的查找方法。只有封存题确认有效才启用，效果不能保持就撤回"], end: ["when the exam of the search reaches 88 percent", "检索考试达到 88% 时"] },
  notes: { name: ["Use of the learner's notes", "学习笔记的使用"], what: ["Tries which notes may be read as facts. A second model judges them, and the finance quiz must not get worse", "试验哪些笔记可以当作事实来读。由另一个模型评判，财务测验成绩不能下降"], end: ["no end date", "没有结束日期"] },
  watch: { name: ["Watch and repair", "看护与修复"], what: ["Sees what goes wrong and acts on it", "发现出错的地方并处理"], end: ["no end date", "没有结束日期"] },
  // the rest of what the Mac runs, page Mac schedule
  learner: { name: ["Learner", "学习程序"], what: ["Reads the library, writes short claims and checks them against their source", "阅读资料库，写下简短的结论，并对照出处检查"], end: ["", ""] },
  night: { name: ["Night shift", "夜班"], what: ["Downloads, files, indexes, tests, and sends the report by mail", "下载、归档、建索引、测试，并用邮件发送报告"], end: ["", ""] },
  wiki: { name: ["Wiki drafts", "维基草稿"], what: ["Writes drafts of wiki pages from files that changed", "根据有变化的文件写维基页面草稿"], end: ["", ""] },
  site: { name: ["Jobs from this site", "本网站的作业"], what: ["Buttons you press here, and the translation into Chinese after a sync", "你在这里按的按钮，以及同步后的中文翻译"], end: ["", ""] },
  timed: { name: ["Programs with a fixed time", "定时程序"], what: ["Backup, data checks and refreshes, listed below", "备份、数据检查和更新，见下面的列表"], end: ["", ""] },
};

export const WHEN: Record<string, Two> = {
  learner: ["All day, whenever the models are free", "全天，只要模型空闲"], engine: ["10 PM to about 2 PM, not during the night shift", "晚上 10 点到下午 2 点左右，夜班时停下"], night: ["3:15 AM to about 4:20 AM, Mondays again at 5:10 AM", "凌晨 3:15 到 4:20 左右，周一 5:10 再来一次"], wiki: ["11 PM to 7 AM, when files changed", "晚上 11 点到早上 7 点，文件有变化时"],
  missions: ["Chooses about 4 a day, starts again what was cut off, or when you ask", "每天自己选约 4 个，中断的会重新开始，或者你提出时"], mind: ["Every 3 hours", "每 3 小时"], ideas: ["Every 6 hours, when nothing else runs", "每 6 小时，没有别的工作时"], follow: ["Every 2 hours, when nothing else runs", "每 2 小时，没有别的工作时"], loops: ["3 to 100 a day, you set it on the page Loops", "每天 3 到 100 次，在“改进循环”页设置"],
  watch: ["Looks every minute, acts when something is wrong", "每分钟看一次，出错时处理"], site: ["When you press a button, or after a sync", "你按按钮时，或同步之后"], timed: ["At the times below", "按下面的时间"], asks: ["Once a night", "每晚一次"], news: ["Once a day, on workdays also in the evening", "每天一次，工作日傍晚再看"], scout: ["Once a day", "每天一次"],
};
// What a group is made of
export const PART: Record<string, Two> = {
  corpus: ["documents read into claims", "读成结论的文件"], sourcecheck: ["rounds: claims against their source", "轮：结论对照出处"], verify: ["rounds: claims against each other", "轮：结论互相对照"], promote: ["rounds: good claims moved up", "轮：好的结论升级"], coverage: ["looks at how much was read", "次：看读了多少"], replay: ["looks at failed requests", "次：看失败的请求"], selfobserve: ["looks at its own failed tool calls", "次：看自己失败的工具调用"], conversation: ["looks at conversations", "次：看对话"], dashboard: ["updates of its numbers", "次：更新自己的数字"], memory: ["models unloaded", "次：卸载模型"],
  exam: ["exam runs", "次考试"], propose: ["changes proposed", "个改动提案"], ideas: ["rounds of ideas", "轮想法"], why: ["searches for a cause", "次找原因"], know: ["lessons written", "条经验"],
  solve: ["problems worked on", "个问题"], answer: ["questions answered", "个回答"], improve: ["rules tried", "条规则"], script: ["scripts", "个脚本"], design: ["designs", "个设计"], teach: ["study cards", "组学习卡片"], tune: ["trainings", "次训练"], source: ["missing sources", "个缺少的来源"],
  row: ["rows of DoD's pages", "行国防部页面"], cost: ["cost totals", "个总成本"], setting: ["settings of the learner", "个学习设置"], idea: ["ideas of the local model", "个本机模型的想法"],
  ticket: ["tickets for the coach", "张给教练的单子"], resume: ["missions taken up again", "次继续任务"], again: ["tries again", "次重试"], wait: ["waits", "次等待"], services: ["services started again", "次重启服务"], smaller: ["smaller steps", "次改小步骤"], owner: ["questions to you", "个问你的问题"], "services+resume": ["services started and mission taken up", "次重启服务并继续任务"],
  drafts: ["runs", "次运行"], round: ["rounds", "轮"], run: ["runs", "次运行"],
  "site.translate": ["translations into Chinese", "次中文翻译"], "search.improve": ["steps of the search to improve itself", "次检索自我改进"], "notes.trial": ["trials of how the notes are used", "次笔记用法试验"], "models.start": ["starts of the models", "次启动模型"], "raw.audit": ["counts of the raw store", "次清点原始文件库"], "site.check": ["checks of this site", "次检查本网站"], "collect.source": ["sources downloaded", "个下载的来源"], "backup.check": ["checks of the copies", "次检查备份"], "backup.test": ["tests of a restore", "次恢复测试"], "fact.draft": ["drafts of gold facts", "次起草金标准事实"], "fact.redo": ["gold facts done again", "次重做金标准事实"], "ref.build": ["builds of the FMR list", "次生成 FMR 总目录"], "ref.exam": ["FMR exams", "次 FMR 考试"], "ref.prefer": ["rankings of the FMR editions", "次 FMR 版本排序"], "kb.embed": ["numbers for cards", "次给卡片算数字"], "kb.cites": ["links of citations", "次连接引用"], "kb.defines": ["links of definitions", "次连接定义"], "eval.search": ["search exams", "次搜索考试"], "eval.claims": ["samples of claims checked", "次抽查结论"], "eval.code": ["code exams", "次代码考试"], "model.try": ["models tried", "次试用模型"], "books.load": ["loads of shipbuilding books", "次载入造舰预算书"],
};
export const STEP: Record<string, Two> = {
  collect: ["Download the daily sources", "下载每日来源"], apportionments: ["OMB apportionments", "OMB 拨款分配"], "lines of accounting": ["Lines of accounting, all years", "会计科目行，所有年份"], analyze: ["Tune the source list", "调整来源列表"], "award warehouse": ["Award warehouse", "合同数据仓库"], "account months": ["Account data, month by month", "按月的账户数据"], "promote papers": ["Raw papers that search needs", "把检索需要的原始文件移入资料库"], "account briefs": ["USAspending account briefs", "USAspending 账户简报"], kb_sync: ["File new documents", "归档新文件"], "embed new chunks": ["Give new cards their numbers", "给新卡片算数字"], corpus_map: ["Map of the documents", "文件地图"], register: ["Hand new documents to the learner", "把新文件交给学习程序"], "claims index": ["Index of the claims", "结论索引"], learning_feed: ["Audit of the learning chain", "检查学习流程"], "citation index": ["Index of citations", "引用索引"], "definition index": ["Index of definitions", "定义索引"], "retrieval eval": ["Search exam", "搜索考试"], "conversation recall": ["Recall of conversations", "对话记忆"], tests: ["Regression tests", "回归测试"], "corroboration audit": ["Second sources of claims", "结论的第二出处"], "claim verify": ["Claims against their source", "结论对照出处"], report: ["Report by mail", "邮件报告"], dedupe: ["Remove duplicates", "去除重复"], quiz: ["Quiz", "测验"], "agent quiz": ["Quiz of the agent", "智能体测验"], "chat eval": ["Chat exam", "对话考试"], "stream eval": ["Stream exam", "流式考试"], "claim fidelity": ["Sample of claims", "抽查结论"],
};
// The stages of the nightly report (daily_report.py), by their id
export const STAGE: Record<string, Two> = {
  COLLECT: ["Download", "下载"], INGEST: ["File and index", "归档和索引"], STUDY: ["Learner reads", "学习程序阅读"], ANSWER: ["Notes in real answers", "笔记用于真实回答"], AGENT: ["Finance quiz", "财务测验"], CHAT: ["Conversation exam", "对话考试"],
  STREAM: ["Chat box", "聊天框"], CLAIMS: ["Notes against their source", "笔记对照出处"], VERIFY: ["Check of every note", "逐条检查笔记"], RETRIEVE: ["Search exam", "检索考试"],
};
// What the framework does about a finding (kh_risk.py): its last move, or its state when it has not moved yet
export const DOES: Record<string, Two> = {
  ask: ["The source was asked at once", "已立即询问该来源"], again: ["The step was run again by itself", "已自动重新运行该步骤"], trial: ["Another way of using the notes is tried", "正在试用另一种使用笔记的方法"], ticket: ["A ticket is open for its cause", "已为其原因开了求助单"], owner: ["It waits for you", "等你处理"], open: ["Watched. A second night makes it work", "观察中，再出现一晚就开始处理"], real: ["Work on it has begun", "已开始处理"], cleared: ["Settled, the next report decides", "已解决，等下一份报告确认"],
};
// Programs that macOS starts, by their label
export const PROGRAM: Record<string, { name: Two; what: Two }> = {
  "com.llmpowerhouse.pgbackup": { name: ["Copy of the database", "数据库备份"], what: ["The whole library database, the last three copies are kept", "整个资料库数据库，保留最近三份"] },
  "com.llmpowerhouse.embed-backfill": { name: ["Numbers for the cards", "给卡片补数字"], what: ["Looks for cards without numbers and fills them in", "查找没有数字的卡片并补上"] },
  "com.llmpowerhouse.collect-daily": { name: ["Night shift", "夜班"], what: ["Download, file, index, test, report", "下载、归档、索引、测试、报告"] },
  "com.llmpowerhouse.collect-weekly": { name: ["Full collection", "完整下载"], what: ["Asks every source, also the weekly and monthly ones", "向所有来源询问，包括每周和每月的"] },
  "com.dodfm.usaspending-sync": { name: ["USAspending files", "USAspending 文件"], what: ["Asks for a newer version of each file it holds", "逐个询问手上的文件有没有新版本"] },
  "com.dodfm.usaspending-refresh": { name: ["Account data by hand", "手动账户数据"], what: ["Takes in account files that you put into Downloads", "收进你放在下载文件夹里的账户文件"] },
  "com.datamatter.refresh": { name: ["Refresh of datamatter", "更新 datamatter"], what: ["Builds the tables of the site datamatter again and checks them", "重新生成 datamatter 网站的数据表并检查"] },
  "com.llmpowerhouse.logrotate": { name: ["Clean-up of the logs", "清理日志"], what: ["Packs logs that grew too large", "打包过大的日志"] },
  "com.llmpowerhouse.evolve": { name: ["Start of the engine", "启动引擎"], what: ["Wakes the engine for the night", "晚上唤醒引擎"] },
  "com.llmpowerhouse.offsite": { name: ["Copy outside this Mac", "Mac 之外的备份"], what: ["Copies the backup to another disk", "把备份复制到另一块磁盘"] },
  "com.llmpowerhouse.watchdog": { name: ["Watchdog", "看门狗"], what: ["Asks every service for a sign of life and starts it again", "询问每个服务是否正常，必要时重启"] },
  "com.llmpowerhouse.ollama": { name: ["Ollama", "Ollama"], what: ["Runs the large models", "运行大模型"] }, "com.llmpowerhouse.mlx-fast": { name: ["Fast model", "快速模型"], what: ["Small model for quick questions", "回答快问题的小模型"] }, "com.llmpowerhouse.rerank": { name: ["Reranker", "重排模型"], what: ["Puts search results in order", "给搜索结果排序"] },
  "com.llmpowerhouse.stt": { name: ["Speech to text", "语音转文字"], what: ["Writes down what is said", "把说的话写下来"] }, "com.llmpowerhouse.tts": { name: ["Text to speech", "文字转语音"], what: ["Reads text aloud", "朗读文字"] }, "com.llmpowerhouse.image": { name: ["Images", "图片"], what: ["Draws pictures", "画图"] }, "com.llmpowerhouse.postgres": { name: ["Database", "数据库"], what: ["Holds the library: Postgres", "保存资料库：Postgres"] },
  "com.llmpowerhouse.agent-server": { name: ["Agent server", "智能体服务器"], what: ["Answers for brainbank and other sites", "为 brainbank 等网站提供回答"] }, "com.llmpowerhouse.gateway": { name: ["Gateway", "网关"], what: ["Door to the models for older apps", "旧应用访问模型的入口"] }, "com.llmpowerhouse.openwebui": { name: ["Open WebUI", "Open WebUI"], what: ["Chat page on the home network", "家里网络上的聊天页面"] }, "com.llmpowerhouse.deeptutor-backend": { name: ["DeepTutor", "DeepTutor"], what: ["Tutor app", "辅导应用"] },
  "com.llmpowerhouse.wiki-watch": { name: ["Wiki watcher", "维基看守"], what: ["Sees when files of the library change", "发现资料库文件的变化"] }, "com.llmpowerhouse.memgovernor": { name: ["Memory governor", "内存管理器"], what: ["Looks every 20 seconds, puts a model to sleep before memory runs out", "每 20 秒看一次，内存不够前让模型休眠"] }, "com.llmpowerhouse.scheduler": { name: ["Learner", "学习程序"], what: ["Works in hours, one after the other", "按小时一段一段地工作"] },
  "com.macllp.knowledgehub-bridge": { name: ["Bridge of this site", "本网站的桥"], what: ["Holds the clocks of missions, loops and ideas. Its conductor looks every minute", "管理任务、循环和想法的时钟，总指挥每分钟看一次"] },
};
