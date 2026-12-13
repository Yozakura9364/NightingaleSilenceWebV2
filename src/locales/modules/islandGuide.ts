import type { UiMessageMap } from '@/locales/types'
import { msg } from '@/locales/messageHelpers'

export const islandGuideUiMessages: UiMessageMap = {
  'island.guideSelect': msg({ zh: '选择当前开拓等级', en: 'Choose your island rank', ja: '開拓ランクを選択', ko: '현재 개척 랭크 선택', fr: 'Choisir le rang de l’île', de: 'Inselstufe wählen' }),
  'island.guideLevel': msg({ zh: '{count} 级', en: 'Rank {count}', ja: 'ランク{count}', ko: '{count}랭크', fr: 'Rang {count}', de: 'Stufe {count}' }),
  'island.guideMoney': msg({ zh: '蓝票与备料', en: 'Cowries and supplies', ja: '青船貨と準備', ko: '청선화와 준비물', fr: 'Monnaie et stocks', de: 'Kauris und Vorräte' }),
  'island.guideStock': msg({ zh: '工具与建筑备料', en: 'Tools and buildings', ja: '道具・建物の必要素材', ko: '도구와 건물 재료', fr: 'Outils et constructions', de: 'Werkzeug und Gebäude' }),
  'island.guideNow': msg({ zh: '本级用量', en: 'This rank', ja: '今回の必要数', ko: '현재 소요량', fr: 'Rang actuel', de: 'Aktueller Bedarf' }),
  'island.guideNext': msg({ zh: '提前备到 {count} 级', en: 'Prepare for rank {count}', ja: 'ランク{count}の準備', ko: '{count}랭크 사전 준비', fr: 'Préparer le rang {count}', de: 'Für Stufe {count} sammeln' }),
  'island.guideScope': msg({ zh: '只合计下列项目，已有库存可扣除。自选地标、自动照料和工房生产另算。', en: 'Totals cover the listed projects. Budget separately for landmarks, automated care and workshop orders.', ja: '下記の合計です。ランドマーク、自動管理、工房の生産分は別に確保してください。', ko: '아래 항목의 합계입니다. 랜드마크, 자동 관리, 공방 생산 재료는 별도입니다.', fr: 'Total des projets indiqués, hors monuments, entretien automatisé et production des ateliers.', de: 'Summe der aufgeführten Vorhaben. Wahrzeichen, automatische Pflege und Produktion kommen hinzu.' }),
  'island.guideReady': msg({ zh: '本级可采 · 先做所需工具', en: 'Available with this rank’s tools', ja: '今のランクで採集可（要道具）', ko: '현재 도구 제작 후 채집 가능', fr: 'Accessibles avec les outils de ce rang', de: 'Mit Werkzeugen dieser Stufe verfügbar' }),
  'island.guideLater': msg({ zh: '{count} 级起可采', en: 'Gather from rank {count}', ja: 'ランク{count}から採集', ko: '{count}랭크부터 채집', fr: 'Dès le rang {count}', de: 'Ab Stufe {count}' }),
  'island.guideSend': msg({ zh: '派遣远征', en: 'Dispatch expeditions', ja: '探索依頼', ko: '탐험 파견', fr: 'Expéditions', de: 'Expeditionen' }),
  'island.guideRecipe': msg({ zh: '按项目看配方', en: 'Recipes by project', ja: '項目別レシピ', ko: '항목별 제작법', fr: 'Recettes par projet', de: 'Rezepte je Vorhaben' }),
  'island.guideBills': msg({ zh: '各阶段需要另存的稀有材料', en: 'Rare materials to set aside', ja: '段階別の必要レア素材', ko: '단계별 희귀 재료', fr: 'Stocks rares par étape', de: 'Seltene Materialien je Etappe' }),
  'island.guideExtra': msg({ zh: '每行只算这次要花的数量。8 级先升 3 间工房，15 级给第 4 间再留一份。', en: 'Each row is a new expense. Three workshops are upgraded at rank 8 and the fourth is added at rank 15.', ja: '各行はその段階の追加分。ランク8で工房3棟、15で4棟目を用意します。', ko: '각 행은 해당 단계의 추가 소모량입니다. 8랭크에 공방 3개, 15랭크에 4번째를 짓습니다.', fr: 'Chaque ligne est une dépense distincte. Trois ateliers au rang 8, puis le quatrième au rang 15.', de: 'Jede Zeile zeigt den zusätzlichen Bedarf. Drei Werkstätten auf Stufe 8, die vierte ab Stufe 15.' }),
  'island.guideFees': msg({ zh: '每座仓库每天 50 蓝票。按每日结算时的目的地收货，I 至 V 级每次分别带回 2、3、4、5、6 份稀有料。', en: 'Each active granary costs 50 cowries per day. The destination at daily reset determines the drop. Tiers I–V yield 2, 3, 4, 5 and 6 rare items per trip.', ja: 'グラナリー1棟につき1日50青船貨。日次更新時の行き先で決まり、I～Vのレア素材は1回あたり順に2、3、4、5、6個です。', ko: '재료 저장고 하나당 하루 50청선화입니다. 일일 초기화 시점의 목적지에서 I~V 단계별로 희귀 재료 2, 3, 4, 5, 6개를 가져옵니다.', fr: 'Chaque grange coûte 50 assignats par jour. La destination à la réinitialisation détermine les gains. Les paliers I à V donnent 2, 3, 4, 5 et 6 ressources rares.', de: 'Pro Kornkammer und Tag 50 Kauris. Das Ziel bei der täglichen Rücksetzung zählt. Die Stufen I bis V liefern jeweils 2, 3, 4, 5 und 6 seltene Materialien.' }),
  'island.guideWeekly': msg({ zh: '每周赚蓝票', en: 'Weekly cowries', ja: '今週の青船貨', ko: '주간 청선화', fr: 'Assignats de la semaine', de: 'Kauris pro Woche' }),
  'island.guideChallenge': msg({ zh: '每周做两项挑战笔记，采集 100 份素材、出货 20 件工房商品，各得 1,000 蓝票。先给开地和远征留钱。', en: 'The weekly Challenge Log pays 1,000 cowries for gathering 100 materials and another 1,000 for shipping 20 handicrafts. Fund expansions and expeditions first.', ja: '毎週の攻略手帳で素材を100個採集、島産品を20個出荷すると各1,000青船貨。開拓と探索の費用を先に確保します。', ko: '주간 도전수첩에서 재료 100개 채집과 공방 제품 20개 출하로 각 1,000청선화를 받습니다. 개척과 탐험 비용부터 남겨 두세요.', fr: 'Le carnet hebdomadaire rapporte 1 000 assignats azur pour 100 matériaux récoltés et 1 000 pour 20 objets expédiés. Gardez de quoi agrandir et explorer.', de: 'Das wöchentliche Notizbuch bringt je 1.000 Kauris für 100 gesammelte Materialien und 20 verschickte Erzeugnisse. Ausbau und Expeditionen gehen vor.' }),
  'island.guideSample': msg({ zh: '单间工房 · 24 小时示例', en: 'One workshop · 24-hour example', ja: '工房1棟の24時間例', ko: '공방 1곳 · 24시간 예시', fr: 'Une fabrique sur 24 h', de: 'Ein Atelier über 24 Stunden' }),
  'island.guideSampleCost': msg({ zh: '单间一天耗材', en: 'Materials for one workshop-day', ja: '1棟1日分の素材', ko: '공방 1곳의 하루 재료', fr: 'Matériaux par fabrique et par jour', de: 'Material je Atelier und Tag' }),
  'island.guideSchedule': msg({ zh: '每周作 5 休 2。相邻两件要不同且有共同分类，后件产量翻倍，不多扣材料。先用短单攒干劲，再把高人气、低供给的长单放在组合位。示例不保证最高收益。', en: 'Work five days and rest two. Different consecutive crafts sharing a category double the second output without extra materials. Build groove with short orders, then chain longer popular crafts in short supply. Prices vary.', ja: '週5日稼働、2日休み。同じ分類の異なる品を続けると後の生産量が素材追加なしで倍になります。短時間の品でやる気を上げ、人気で供給の少ない長時間の品を後に。相場は変動します。', ko: '주 5일 생산하고 2일 쉽니다. 같은 분류의 다른 제품을 이어 만들면 재료 추가 없이 다음 생산량이 2배가 됩니다. 짧은 작업 뒤에 인기 높고 공급이 적은 긴 작업을 배치하세요. 수익은 달라집니다.', fr: 'Cinq jours de production et deux de repos. Deux objets différents de même catégorie doublent la seconde production sans surcoût. Commencez court puis enchaînez les produits longs, populaires et rares. Le prix varie.', de: 'Fünf Arbeits- und zwei Ruhetage. Verschiedene Artikel derselben Kategorie verdoppeln beim zweiten den Ertrag ohne Mehrkosten. Kurze Aufträge zuerst, dann lange mit hoher Nachfrage und knappem Angebot. Preise schwanken.' }),
  'island.guideReference': msg({ zh: '数据与参考', en: 'Data and references', ja: 'データと参考資料', ko: '데이터 및 참고 자료', fr: 'Données et références', de: 'Daten und Quellen' }),
  'island.guideSourceNote': msg({ zh: '配方、名称和采集点来自本站无人岛数据。数量按本路线合计，先扣掉已有库存。建筑完工要点门牌验收，工房供需以当日游戏面板为准。', en: 'Recipes, names and gathering locations use the island catalog. Subtract your own stock. Inspect completed buildings at their signs and check daily supply in game.', ja: '素材と採集地点は島のデータを使用。所持数を引き、建築後は看板を確認。需給はゲーム内で確認してください。', ko: '섬 데이터로 계산한 수량에서 보유분을 빼세요. 완공 후 표지판을 확인하고 당일 수급은 게임에서 확인하세요.', fr: 'Recettes et lieux issus du catalogue. Déduisez vos stocks, inspectez les panneaux et vérifiez l’offre en jeu.', de: 'Rezepte und Orte stammen aus dem Inselkatalog. Vorräte abziehen, Bauschilder prüfen und das Angebot im Spiel nachsehen.' }),
  'island.guideShipping': msg({ zh: '生产规则和供需', en: 'Workshop and supply', ja: '工房と需給', ko: '공방과 수급', fr: 'Fabriques et offre', de: 'Ateliers und Angebot' }),
  'island.guideUnlocks': msg({ zh: '建岛顺序和开地费用', en: 'Progression and expansion costs', ja: '開拓と費用', ko: '개척 순서와 비용', fr: 'Progression et frais', de: 'Ausbau und Kosten' }),
  'island.guideChallenges': msg({ zh: '每周挑战', en: 'Weekly challenges', ja: '攻略手帳', ko: '주간 도전', fr: 'Défis hebdomadaires', de: 'Wochenaufgaben' }),
  'island.guideOrchard': msg({ zh: '作物没成熟时，沿用 12 级的手采材料例单。', en: 'Use the rank 12 gathering example until crops mature.', ja: '収穫前はランク12の例を利用できます。', ko: '수확 전에는 12랭크 예시를 쓰세요.', fr: 'Avant la récolte, reprenez l’exemple du rang 12.', de: 'Bis zur Ernte den Vorschlag für Stufe 12 nutzen.' }),
  'island.guidePerDay': msg({ zh: '3 级建好工房后，先留出扩建材料，再用余量排产。', en: 'After building the workshop at rank 3, reserve construction materials before scheduling orders.', ja: 'ランク3で工房を建てたら、建築素材を確保してから生産を始めます。', ko: '3랭크에 공방을 지으면 건설 자재부터 남기고 생산하세요.', fr: 'Dès le rang 3, réservez les matériaux de construction avant de produire.', de: 'Ab Stufe 3 zuerst Baumaterial zurücklegen und dann produzieren.' }),
  'island.guideLoading': msg({ zh: '正在加载建岛流程…', en: 'Loading island progression…', ja: '開拓手順を読み込み中…', ko: '개척 순서 불러오는 중…', fr: 'Chargement du parcours…', de: 'Inselausbau wird geladen…' }),
  'island.guideTrips': msg({ zh: '8 级备料示例', en: 'Expeditions for rank 8', ja: 'ランク8の探索例', ko: '8랭크 준비 예시', fr: 'Exemple pour le rang 8', de: 'Beispiel für Stufe 8' }),
  'island.guideTripsExample': msg({ zh: '两座 II 级仓库从零开始，前两次每日结算都各派一队去溪流、一队去森林。第 3 次只派溪流，合计 5 趟花 250 蓝票。有存货就先扣掉，每缺 3 份派 1 趟，零头再派 1 趟。', en: 'With two tier II granaries and no stock, send one team to each destination for two daily resets. At the third reset, send only to Fatal Falls. Five trips cost 250 cowries. Subtract stock first and round each shortage up to a multiple of 3.', ja: 'IIが2棟で在庫ゼロなら、最初の2回は渓流と森林に1棟ずつ、3回目は渓流だけに依頼。計5回で250青船貨。在庫を引いた不足分をそれぞれ3で割り、端数は切り上げます。', ko: 'II 단계 창고 2개에 재고가 없다면 처음 두 번은 시냇물과 삼림에 각각 한 팀씩, 세 번째는 시냇물에만 파견하세요. 총 5회에 250청선화입니다. 재고를 빼고 각 부족분을 3으로 나눠 올림하세요.', fr: 'Sans stock et avec deux granges II, envoyez une équipe à chaque destination pendant deux jours, puis au ruisseau seul le troisième. Cinq sorties coûtent 250 assignats. Déduisez les stocks, divisez chaque manque par 3 et arrondissez au supérieur.', de: 'Mit zwei Kornkammern II und ohne Vorräte zunächst zweimal je ein Team an den Strom und in den Wald schicken. Beim dritten Wechsel nur an den Strom. Fünf Reisen kosten 250 Kauris. Vorrat abziehen, jeden Fehlbestand durch 3 teilen und aufrunden.' }),
  'island.guideVisions': msg({ zh: '开拓目标与蓝票奖励', en: 'Visions and cowries', ja: '開拓目標と報酬', ko: '개척 목표와 보상', fr: 'Objectifs et récompenses', de: 'Ausbauziele und Belohnungen' }),
  'island.guideXp': msg({ zh: '赶等级先排满工房，记得找负责人结算出货。每间成功生产 1 小时得 70 经验，排满 24 小时得 1,680。等施工时，选 11 个缺料的采集点循环跑，每采一次得 10 经验。', en: 'Fill your workshops and collect the export proceeds. Each productive hour gives 70 XP per workshop, or 1,680 over 24 hours. While building, loop through 11 useful gathering nodes for 10 XP per gather.', ja: '工房の予定を埋め、出荷の精算を忘れずに。1棟の生産1時間につき経験値70、24時間で1,680です。建設中は必要な素材の採集場所を11か所回り、採集1回につき経験値10を得ます。', ko: '공방 일정을 채우고 출하 정산을 받으세요. 공방 한 곳에서 생산한 시간당 경험치 70, 하루 24시간이면 1,680입니다. 공사 중에는 필요한 채집 지점 11곳을 돌며 채집 한 번당 경험치 10을 얻으세요.', fr: 'Remplissez les plannings et validez les expéditions. Une fabrique rapporte 70 PX par heure de production, soit 1 680 en 24 h. Pendant les travaux, enchaînez 11 points de récolte utiles pour 10 PX par récolte.', de: 'Ateliers auslasten und die Ausfuhr abrechnen. Pro Produktionsstunde gibt es je Atelier 70 EP, in 24 Stunden 1.680. Während des Baus 11 passende Sammelstellen im Kreis ablaufen. Jeder Sammelvorgang gibt 10 EP.' }),
  'island.guideGathering': msg({ zh: '采集循环与经验', en: 'Gathering and XP', ja: '採集と経験値', ko: '채집과 경험치', fr: 'Récolte et expérience', de: 'Sammeln und EP' }),
  'island.guideTitle1': msg({
    zh: '先做石斧，再盖木屋',
    en: 'Craft the hatchet and build your cabin',
    ja: '石斧を作ってホールを建てる',
    ko: '돌도끼를 만들고 회관 짓기',
    fr: 'Fabriquer la hache et bâtir la hutte',
    de: 'Steinaxt herstellen und Strandhütte bauen'
  }),
  'island.guideAction1': msg({
    zh: '跟猫耳小员接目标。先捡小树枝 2、石材 2、棕榈叶 3 做石斧，再砍棕榈原木。木屋盖好就去报告。',
    en: 'Check your visions with the Felicitous Furball. Gather 2 branches, 2 stones and 3 palm leaves for the hatchet, then chop palm logs. Report back once the cabin is built.',
    ja: 'ねこみみさんの案内に従い、小枝2、石材2、パームリーフ3で石斧を作ります。パーム原木を切り、ホールを建てて報告しましょう。',
    ko: '개척 목표를 받고 잔가지 2개, 석재 2개, 야자나무 잎 3개로 돌도끼를 만드세요. 야자나무 원목을 베어 회관을 짓고 보고합니다.',
    fr: 'Suivez les objectifs. Prenez 2 branches, 2 pierres et 3 palmes pour la hache. Coupez des palmiers puis validez la construction de la hutte.',
    de: 'Den Ausbauzielen folgen. Für die Axt 2 Zweige, 2 Steine und 3 Palmwedel sammeln. Dann Palmen fällen und den Bau der Hütte melden.'
  }),
  'island.guideTip1': msg({
    zh: '木屋奖励 500 蓝票先存下。前四个开拓目标共给 3,700，够付到 5 级的基础扩建。',
    en: 'Save the first 500 cowries. The first four visions pay 3,700 in total, enough for the basic expansions through rank 5.',
    ja: '最初の500青船貨は貯めておきます。最初の開拓目標4つで計3,700を獲得でき、ランク5までの拡張費を賄えます。',
    ko: '처음 받은 500청선화는 아껴 두세요. 개척 목표 4개까지 총 3,700청선화를 받아 5랭크까지 기본 확장 비용을 댈 수 있습니다.',
    fr: 'Gardez les 500 premiers assignats azur. Les quatre premiers objectifs rapportent 3 700 en tout, assez pour les extensions de base jusqu’au rang 5.',
    de: 'Die ersten 500 Kauris sparen. Die ersten vier Ziele bringen zusammen 3.700 und decken den grundlegenden Ausbau bis Stufe 5.'
  }),
  'island.guideTitle2': msg({
    zh: '种下第一批作物，抓小型动物',
    en: 'Plant crops and catch small animals',
    ja: '畑に種をまき、小型動物を捕まえる',
    ko: '첫 씨앗을 심고 소형 동물 잡기',
    fr: 'Semer et capturer un petit animal',
    de: 'Aussäen und kleine Tiere fangen'
  }),
  'island.guideAction2': msg({
    zh: '先整地、播种、浇水，再开牧场。用捕兽网抓附近的小型动物，喂食后交任务。等作物生长时，先备石锤和两间工房的原料。',
    en: 'Open the cropland, sow and water it. Set up the pasture, net a nearby small animal and feed it. Gather materials for the hammer and two workshops while the crops grow.',
    ja: '畑を開いて種まきと水やりを済ませ、放牧地へ。近くの小型動物を網で捕まえ、餌を与えます。成長を待つ間に石槌と工房2棟の素材を集めます。',
    ko: '밭을 열어 씨앗을 심고 물을 준 뒤 목장을 여세요. 근처 소형 동물을 그물로 잡아 먹이를 주고, 작물이 자라는 동안 돌망치와 공방 2곳에 필요한 재료를 모으세요.',
    fr: 'Ouvrez le champ, semez et arrosez. Aménagez le pâturage, capturez un petit animal au filet et nourrissez-le. Préparez le marteau et deux fabriques pendant la pousse.',
    de: 'Feld anlegen, säen und gießen. Danach die Weide öffnen, ein kleines Tier in der Nähe mit dem Netz fangen und füttern. Während der Wachstumszeit Material für Steinhammer und zwei Ateliers sammeln.'
  }),
  'island.guideTip2': msg({
    zh: '耕地和牧场两个目标合计给 1,700 蓝票。先留住作物和动物产物，后面排工房会用到。',
    en: 'The two visions pay 1,700 cowries together. Keep produce and leavings for later workshop orders.',
    ja: '畑と放牧地の目標で計1,700青船貨。収穫物と動物の素材は工房用に残します。',
    ko: '밭과 목장 목표에서 총 1,700청선화를 받습니다. 작물과 동물 생산물은 공방을 위해 남겨 두세요.',
    fr: 'Les deux objectifs rapportent 1 700 assignats en tout. Conservez les récoltes et les produits animaux pour les fabriques.',
    de: 'Die Ziele für Feld und Weide bringen zusammen 1.700 Kauris. Ernte und Tierprodukte für spätere Aufträge aufbewahren.'
  }),
  'island.guideTitle3': msg({
    zh: '两间工房尽早开工',
    en: 'Get both workshops running',
    ja: '工房2棟を早めに稼働させる',
    ko: '공방 두 곳을 일찍 가동하기',
    fr: 'Lancer les deux fabriques',
    de: 'Beide Ateliers früh in Betrieb nehmen'
  }),
  'island.guideAction3': msg({
    zh: '找开拓小员 1 号整地，做石锤，采石灰岩。先交第一间工房的目标，随即动工第二间。建筑完工后点门牌验收，别让生产空等。',
    en: 'Have Pathfinder I clear the plots. Craft the hammer and mine limestone. Report the first workshop and start the second. Check each signboard when construction ends.',
    ja: '1号に整地を依頼し、石槌で石灰岩を採集します。1棟目の目標を報告して2棟目も着工。完成したら看板を確認します。',
    ko: '1호에게 부지 정리를 맡기고 돌망치로 석회암을 캐세요. 첫 공방 목표를 보고하고 바로 두 번째 공방을 지으세요. 완공되면 표지판을 확인합니다.',
    fr: 'Faites défricher les terrains par le nº 1. Fabriquez le marteau et récoltez du calcaire. Validez la première fabrique et commencez la seconde. Inspectez les panneaux après les travaux.',
    de: 'Nr. 1 die Flächen freilegen lassen, den Steinhammer herstellen und Kalkstein abbauen. Das erste Atelier melden und gleich das zweite beginnen. Nach Abschluss die Bauschilder prüfen.'
  }),
  'island.guideTip3': msg({
    zh: '第一间工房的目标给 1,500 蓝票。先排下个完整工作日，再去采木屋 II、开地设备和第一座地标要用的材料。',
    en: 'The first workshop vision pays 1,500 cowries. Schedule the next full working day, then gather for Cabin II, the next set of tools and a landmark.',
    ja: '最初の工房で1,500青船貨。次の稼働日を予約し、ホールII、開拓用具、最初のランドマークの素材を集めます。',
    ko: '첫 공방 목표 보상은 1,500청선화입니다. 다음 작업일 일정을 채운 뒤 회관 2단계와 개척 장비, 첫 명소 재료를 모으세요.',
    fr: 'La première fabrique rapporte 1 500 assignats. Planifiez la prochaine journée entière. Réservez les matériaux pour la hutte II, les outils de pionnier et le premier monument.',
    de: 'Das erste Atelier bringt 1.500 Kauris. Den nächsten vollen Arbeitstag planen, dann Material für Hütte II, Bauausstattung und das erste Wahrzeichen sammeln.'
  }),
  'island.guideTitle4': msg({
    zh: '先升木屋，再扩耕地和牧场',
    en: 'Upgrade the cabin before the cropland and pasture',
    ja: 'ホールの次に畑と放牧地を拡張',
    ko: '회관부터 올리고 밭과 목장 확장',
    fr: 'Agrandir la hutte avant le champ et le pâturage',
    de: 'Erst die Hütte, dann Feld und Weide'
  }),
  'island.guideAction4': msg({
    zh: '木屋升 II 后，把耕地和牧场各升 II。制作开拓设备，找 2 号开第一块地标用地，先建材料够用的风车或树屋。',
    en: 'Renovate the cabin to II, then expand both the cropland and pasture to II. Make the builder’s tools, see Pathfinder II and start a windmill or tree fort.',
    ja: 'ホールをIIにして畑と放牧地もIIへ。開拓用具を作って2号に整地を依頼し、手持ちの素材で風車かツリーハウスを建てます。',
    ko: '회관을 2단계로 올린 뒤 밭과 목장도 2단계로 확장하세요. 개척 장비를 만들어 2호에게 부지를 맡기고 재료가 있는 풍차나 나무집을 지으세요.',
    fr: 'Passez la hutte au palier II, puis le champ et le pâturage. Fabriquez les outils et envoyez le nº 2 défricher. Selon vos stocks, construisez le moulin ou la cabane perchée.',
    de: 'Hütte auf II ausbauen, dann Feld und Weide auf II bringen. Ausrüstung herstellen und Nr. 2 beauftragen. Je nach Material eine Windmühle oder ein Baumhaus bauen.'
  }),
  'island.guideTip4': msg({
    zh: '本级留 2,500 蓝票，耕地和牧场各 1,000，开地 500。另留 1,000 给 5 级开地。现在先采铜矿、石灰岩和两种原木。',
    en: 'Reserve 2,500 cowries for this rank, 1,000 per expansion and 500 for clearing. Save another 1,000 for rank 5. Gather copper, limestone and both kinds of logs.',
    ja: '畑と放牧地に各1,000、整地に500の計2,500青船貨。次の整地にさらに1,000を残し、銅鉱、石灰岩、原木2種を集めます。',
    ko: '밭과 목장에 각각 1,000, 부지에 500으로 총 2,500청선화입니다. 다음 부지 비용 1,000도 남겨 두고 구리 광석과 석회암, 원목 두 종류를 모으세요.',
    fr: 'Gardez 2 500 assignats, dont 1 000 par extension et 500 pour le terrain. Prévoyez 1 000 de plus au rang 5. Récoltez cuivre, calcaire et les deux types de rondins.',
    de: '2.500 Kauris einplanen, je 1.000 für Feld und Weide und 500 fürs Freilegen. Weitere 1.000 für Stufe 5 sparen. Kupfererz, Kalkstein und beide Holzarten sammeln.'
  }),
  'island.guideTitle5': msg({
    zh: '第一座仓库落成就派溪流',
    en: 'Dispatch to Fatal Falls as soon as the granary opens',
    ja: 'グラナリーが完成したらすぐ渓流へ',
    ko: '저장고를 짓자마자 시냇물로 파견',
    fr: 'Envoyer la première équipe au ruisseau',
    de: 'Die erste Expedition an den Strom schicken'
  }),
  'island.guideAction5': msg({
    zh: '做铜铲挖黏土、锡砂，再找 3 号开地。第 1 座屯货仓库和第 3 间工房同时开建，再补第 2 座地标。仓库验收后立刻派溪流，先为工房 III 攒石榴石原石。',
    en: 'Craft the shovel, gather clay and tinsand and clear land with Pathfinder III. Build workshop 3, granary 1 and landmark 2. Check the granary signboard and send the first expedition to Fatal Falls for raw garnets.',
    ja: 'スコップで粘土と砂錫を集め、3号に整地を依頼。工房3棟目とグラナリー1棟目を並行して建て、ランドマークも2つ目へ。看板を確認し、渓流でガーネット原石を集めます。',
    ko: '삽으로 점토와 사석을 모아 3호에게 부지를 맡기세요. 세 번째 공방과 첫 저장고를 함께 짓고 두 번째 명소를 만드세요. 저장고 표지판을 확인한 즉시 시냇물로 보내 석류석 원석을 모읍니다.',
    fr: 'Avec la pelle, récoltez argile et cassitérite. Confiez le terrain au nº 3. Lancez ensemble la troisième fabrique et la première grange, puis le deuxième monument. Dès la grange prête, envoyez une équipe au Ruisseau cristallin pour les grenats bruts.',
    de: 'Mit der Schaufel Lehm und Zinnsand sammeln. Nr. 3 beauftragen und das dritte Atelier sowie die erste Kornkammer gleichzeitig bauen. Das zweite Wahrzeichen ergänzen. Nach Abnahme der Kornkammer am Schnellenden Strom Rohgranat sammeln lassen.'
  }),
  'island.guideTip5': msg({
    zh: '开地要 1,000 蓝票。若更急着攒稀有料，也可先建双仓，分别派溪流和森林，7 级再补第 3 间工房。下方用量按先建第 3 间工房计算。',
    en: 'Clearing costs 1,000 cowries. For earlier rare drops, build two granaries first, send one to each destination and add workshop 3 at rank 7. The lists below assume workshop 3 first.',
    ja: '整地に1,000青船貨。レア素材を急ぐ場合は先にグラナリー2棟を建て、渓流と森林へ。工房3棟目はランク7に回せます。下表は工房優先の場合です。',
    ko: '부지 비용은 1,000청선화입니다. 희귀 재료가 급하면 저장고 2개부터 지어 시냇물과 삼림으로 보내고 공방은 7랭크에 추가하세요. 아래 수량은 공방을 먼저 짓는 기준입니다.',
    fr: 'Le terrain coûte 1 000 assignats. Pour les ressources rares en priorité, bâtissez deux granges, visez le ruisseau et les bois et ajoutez la troisième fabrique au rang 7. Le tableau privilégie la fabrique.',
    de: 'Die Fläche kostet 1.000 Kauris. Für frühere seltene Materialien zuerst zwei Kornkammern bauen und an Strom und Wald schicken. Atelier 3 folgt dann auf Stufe 7. Die Liste zieht Atelier 3 vor.'
  }),
  'island.guideTitle6': msg({
    zh: '铜镰到手，集中采麻',
    en: 'Craft the scythe and gather hemp',
    ja: '鎌で麻をまとめて採集',
    ko: '구리낫으로 마 수확',
    fr: 'Récolter le chanvre à la faux',
    de: 'Mit der Kupfersense Hanf sammeln'
  }),
  'island.guideAction6': msg({
    zh: '用铜镰采麻，3 间工房和 1 座仓库升 II 共用 40 份麻。材料够一间就先动工。趁施工补棉花、麻、锡砂，给 7 级开地和木屋留料。',
    en: 'Craft the scythe. The three workshops and one granary need 40 hemp for tier II. Start each upgrade as soon as it is funded, then stock cotton, hemp and tinsand for rank 7.',
    ja: '鎌を作り、工房3棟とグラナリー1棟のIIへの改築に麻40を集めます。揃った棟から着工し、綿花、麻、砂錫を次の拡張に備えます。',
    ko: '공방 3곳과 저장고 1곳을 2단계로 올리는 데 마가 40개 필요합니다. 재료가 모이는 대로 공사를 시작하고 다음 확장을 위해 목화와 마, 사석을 모으세요.',
    fr: 'Il faut 40 chanvres pour passer les trois fabriques et la grange au palier II. Démarrez les travaux dès que possible, puis stockez coton, chanvre et cassitérite.',
    de: 'Für drei Ateliers und eine Kornkammer auf II sind 40 Hanf nötig. Jeden Ausbau so früh wie möglich beginnen. Nebenbei Baumwolle, Hanf und Zinnsand für Stufe 7 sammeln.'
  }),
  'island.guideTip6': msg({
    zh: '仓库 II 每次带回 3 份稀有料。缺石榴石原石就续派溪流，够 9 颗后转森林。建筑还没升级前，别把稀有料卖掉或排进生产。',
    en: 'Granary II brings back 3 rare materials per trip. Keep running Fatal Falls until you have 9 raw garnets, then switch to Wild Woods. Save both drops for upgrades.',
    ja: 'グラナリーIIでは1回にレア素材3個。ガーネット原石が9個に達したら渓流から森林へ。改築分は出荷や生産に使わず確保します。',
    ko: '2단계 저장고는 한 번에 희귀 재료 3개를 가져옵니다. 석류석 원석 9개를 모으면 삼림으로 바꾸세요. 업그레이드 재료는 판매나 생산에 쓰지 마세요.',
    fr: 'La grange II rapporte 3 ressources rares par sortie. À 9 grenats bruts, passez du ruisseau aux Bois sauvages. Réservez ces ressources aux travaux.',
    de: 'Kornkammer II liefert pro Reise 3 seltene Materialien. Bei 9 Rohgranaten vom Strom in den Weiten Wald wechseln. Ausbauvorräte weder verkaufen noch verarbeiten.'
  }),
  'island.guideTitle7': msg({
    zh: '补第二座仓库，分头备齐稀有料',
    en: 'Add the second granary and split expeditions',
    ja: 'グラナリーを2棟にして探索を分担',
    ko: '저장고를 추가하고 두 지역으로 파견',
    fr: 'Créer la seconde grange et répartir les équipes',
    de: 'Zweite Kornkammer bauen und Teams aufteilen'
  }),
  'island.guideAction7': msg({
    zh: '升木屋 III，做青铜渔叉和开地设备。找 4 号开地，补第 2 座仓库并升 II，再建第 3 座地标。两仓分派溪流、森林，按缺口换线。',
    en: 'Upgrade to Cabin III and craft the bronze gig and builder’s tools. Clear land with Pathfinder IV, add the second granary and take it to II. Build landmark 3. Split expeditions between Fatal Falls and Wild Woods.',
    ja: 'ホールIII、銛、開拓用具を用意。4号に整地を頼み、グラナリー2棟目をIIまで改築します。ランドマーク3つ目を建て、渓流と森林に分けて探索します。',
    ko: '회관을 3단계로 올리고 청동작살과 개척 장비를 만드세요. 4호에게 부지를 맡겨 두 번째 저장고를 짓고 2단계로 올리세요. 세 번째 명소를 짓고 시냇물과 삼림에 각각 파견합니다.',
    fr: 'Passez à la hutte III. Préparez harpon et outils et confiez le terrain au nº 4. Bâtissez la seconde grange, passez-la au palier II et ajoutez le troisième monument. Ciblez le ruisseau et les bois.',
    de: 'Hütte III, Bronzeharpune und Bauausstattung vorbereiten. Nr. 4 beauftragen, die zweite Kornkammer bauen und auf II bringen. Das dritte Wahrzeichen bauen. Je ein Team an den Strom und in den Wald schicken.'
  }),
  'island.guideTip7': msg({
    zh: '本级预留 4,500 蓝票，开地、耕地 III、牧场 III 各 1,500。钱紧先开地让仓库跑起来。鹤嘴锄的原木 3、铜矿 4、锡砂 4、棉花 3 先留好。',
    en: 'Set aside 4,500 cowries, 1,500 each for land, Cropland III and Pasture III. Clear land first if funds are low. Keep 3 logs, 4 copper ore, 4 tinsand and 3 cotton for the beakaxe.',
    ja: '整地と畑III、放牧地IIIに各1,500、計4,500青船貨。足りなければ整地を優先。次の道具に原木3、銅鉱4、砂錫4、綿花3を残します。',
    ko: '부지, 밭 3단계, 목장 3단계에 각각 1,500으로 총 4,500청선화가 듭니다. 부족하면 부지부터 여세요. 곡괭이용 원목 3, 구리 광석 4, 사석 4, 목화 3을 남겨 두세요.',
    fr: 'Prévoyez 4 500 assignats, soit 1 500 chacun pour le terrain, le champ III et le pâturage III. Priorité au terrain. Gardez 3 rondins, 4 cuivres, 4 cassitérites et 3 cotons pour la pioche.',
    de: 'Je 1.500 Kauris für Freilegung, Feld III und Weide III einplanen, insgesamt 4.500. Bei Geldmangel zuerst die Fläche öffnen. Für die Spitzhacke 3 Holzscheite, 4 Kupfererze, 4 Zinnsand und 3 Baumwollkapseln aufheben.'
  }),
  'island.guideTitle8': msg({
    zh: '做鹤嘴锄，优先把三间工房升到 III',
    en: 'Make the beakaxe and upgrade three workshops',
    ja: 'つるはしを作り、工房3棟をIIIへ',
    ko: '곡괭이를 만들고 공방 3곳을 3단계로',
    fr: 'Préparer la pioche et les trois fabriques III',
    de: 'Spitzhacke herstellen und drei Ateliers auf III bringen'
  }),
  'island.guideAction8': msg({
    zh: '先做鹤嘴锄。3 间工房和 2 座仓库升 III 共要铁矿 75、花岗岩 65。每凑到 3 颗石榴石原石就能开一间工房，每 3 根云杉原木可升一座仓库。',
    en: 'Make the beakaxe. For three workshops and two granaries at III, gather 75 iron ore and 65 leucogranite. Each workshop needs 3 raw garnets and each granary needs 3 spruce logs.',
    ja: '工房3棟とグラナリー2棟をIIIにするには鉄鉱75、花崗岩65が必要。工房1棟にガーネット原石3、グラナリー1棟にスプルース原木3を使います。',
    ko: '공방 3곳과 저장고 2곳에 철 광석 75개와 화강암 65개가 필요합니다. 공방 한 곳당 석류석 원석 3개, 저장고 한 곳당 가문비나무 원목 3개도 준비하세요.',
    fr: 'Pour trois fabriques et deux granges au palier III, extrayez 75 minerais de fer et 65 granites. Ajoutez 3 grenats bruts par fabrique et 3 rondins d’épicéa par grange.',
    de: 'Für drei Ateliers und zwei Kornkammern auf III insgesamt 75 Eisenerze und 65 Granit abbauen. Jedes Atelier braucht 3 Rohgranate, jede Kornkammer 3 Fichtenholzscheite.'
  }),
  'island.guideTip8': msg({
    zh: '用海产排班，把矿石留给建筑。另存 3,000 蓝票给 9 级开地。若要建灯塔，建筑稀有料够后派山取 3 份银矿。',
    en: 'Run seafood orders to save ore. Reserve 3,000 cowries for rank 9. For a lighthouse, dispatch to the mountains for 3 silver ore after securing upgrade materials.',
    ja: '海産物を使って鉱石を節約し、次の整地費3,000青船貨を確保。灯台を選ぶなら改築分の確保後に山で銀鉱3を集めます。',
    ko: '해산물로 생산해 광석을 아끼고 다음 부지에 3,000청선화를 남기세요. 등대를 지으려면 업그레이드 재료부터 확보한 뒤 산으로 보내 은 광석 3개를 모으세요.',
    fr: 'Produisez à partir de fruits de mer pour garder le minerai. Réservez 3 000 assignats pour le terrain suivant. Pour un phare, récoltez ensuite 3 minerais d’argent à la montagne.',
    de: 'Meeresprodukte verarbeiten, um Erz zu sparen. 3.000 Kauris für die nächste Fläche aufheben. Für den Leuchtturm danach am Berg 3 Silbererze beschaffen lassen.'
  }),
  'island.guideTitle9': msg({
    zh: '建第四座地标，解锁黑铁手斧',
    en: 'Finish the fourth landmark and get the iron hatchet',
    ja: '4つ目のランドマークと鉄の斧',
    ko: '네 번째 명소와 손도끼',
    fr: 'Quatrième monument et hachette en fer',
    de: 'Viertes Wahrzeichen und Eisenaxt'
  }),
  'island.guideAction9': msg({
    zh: '找 5 号开地。确认小岛木屋、耕地、牧场都已升 III，补齐 3 间工房、2 座仓库、4 座地标并验收。做黑铁手斧，采天然树脂和木化石。',
    en: 'Clear land with Pathfinder V. Check that your cabin, cropland and pasture are at III. Finish and inspect three workshops, two granaries and four landmarks. Make the iron hatchet and gather resin and wood opals.',
    ja: '5号に整地を依頼。ホール、畑、放牧地をIIIにし、工房3棟、グラナリー2棟、ランドマーク4つの看板を確認。鉄の斧で天然樹脂とウッドオパールを集めます。',
    ko: '5호에게 부지를 맡기고 회관, 밭, 목장이 3단계인지 확인하세요. 공방 3곳, 저장고 2곳, 명소 4곳의 완공을 확인합니다. 손도끼로 천연수지와 목단백석을 모으세요.',
    fr: 'Faites défricher par le nº 5. Vérifiez la hutte, le champ et le pâturage III, puis les panneaux des trois fabriques, deux granges et quatre monuments. Récoltez résine et bois opalisé à la hachette.',
    de: 'Nr. 5 beauftragen. Hütte, Feld und Weide auf III sowie die Schilder von drei Ateliers, zwei Kornkammern und vier Wahrzeichen prüfen. Mit der Eisenaxt Naturharz und Holzopale sammeln.'
  }),
  'island.guideTip9': msg({
    zh: '开地要 3,000 蓝票，填满本阶段用地的目标可领 5,000。赶进度就选现有材料够的地标，不必等特殊材料。',
    en: 'Clearing costs 3,000 cowries. The vision for filling the available plots pays 5,000. Pick a landmark you can build now instead of waiting for rare materials.',
    ja: '整地は3,000青船貨、全区画を埋める目標は5,000。手持ちですぐ建てられるランドマークを選びます。',
    ko: '부지 비용은 3,000청선화이며 모든 부지를 채우는 목표로 5,000을 받습니다. 지금 가진 재료로 지을 수 있는 명소를 고르세요.',
    fr: 'Le terrain coûte 3 000 assignats. Remplir toutes les parcelles en rapporte 5 000. Choisissez un monument réalisable avec vos stocks.',
    de: 'Freilegen kostet 3.000 Kauris. Für alle belegten Flächen gibt es 5.000. Ein Wahrzeichen wählen, für das die Materialien schon vorhanden sind.'
  }),
  'island.guideTitle10': msg({
    zh: '用飞行缩短采集路线',
    en: 'Shorten gathering trips with flight',
    ja: '飛行で採集の移動時間を短縮',
    ko: '비행으로 채집 동선 줄이기',
    fr: 'Raccourcir les trajets en volant',
    de: 'Sammelwege durch Fliegen verkürzen'
  }),
  'island.guideAction10': msg({
    zh: '完成前段开拓后用飞行采集。先绕山顶密集矿点补石英和铁矿，再绕树木补树脂与木化石，给 12 级的碎岩设备备好料。',
    en: 'Once flight is available, loop the summit for quartz and iron, then gather resin and wood opals from trees for the rank 12 spelunking tools.',
    ja: '飛行解放後は山頂でクォーツと鉄鉱、木から天然樹脂とウッドオパールを集め、ランク12の洞窟開放に備えます。',
    ko: '비행을 열면 산 정상에서 석영과 철 광석을, 나무에서 천연수지와 목단백석을 모아 12랭크 암석 분쇄기를 준비하세요.',
    fr: 'Une fois le vol débloqué, récoltez quartz et fer au sommet, puis résine et bois opalisé sur les arbres pour préparer les outils de forage du rang 12.',
    de: 'Sobald Fliegen möglich ist, auf dem Gipfel Quarz und Eisenerz sammeln. Dann Naturharz und Holzopale für die Felsbrecher-Ausstattung auf Stufe 12 besorgen.'
  }),
  'island.guideTip10': msg({
    zh: '没有新工房要建。排满工作日，采集补经验。库存足够后把溪流多出的 3 颗石榴石原石留给 15 级新工房。',
    en: 'Keep workdays full and gather for extra experience. After the first upgrades, save 3 more raw garnets for the new workshop at rank 15.',
    ja: '工房の予定を埋め、採集で経験値を稼ぎます。ランク15の工房4棟目にガーネット原石を追加で3個確保します。',
    ko: '공방 일정을 채우고 채집으로 경험치를 보충하세요. 15랭크 네 번째 공방을 위해 석류석 원석 3개를 추가로 남겨 두세요.',
    fr: 'Remplissez les jours ouvrés et récoltez pour gagner de l’expérience. Gardez 3 grenats bruts de plus pour la quatrième fabrique au rang 15.',
    de: 'Arbeitstage voll verplanen und beim Sammeln Erfahrung gewinnen. 3 weitere Rohgranate für das vierte Atelier auf Stufe 15 aufbewahren.'
  }),
  'island.guideTitle11': msg({
    zh: '把开洞的五种材料各备十份',
    en: 'Stock ten of each material for the cave',
    ja: '洞窟用の5種類を10個ずつ',
    ko: '동굴 개방 재료 5종을 10개씩',
    fr: 'Réserver dix unités de chaque ressource',
    de: 'Fünf Materialien je zehnmal sammeln'
  }),
  'island.guideAction11': msg({
    zh: '提前备好棕榈原木、铁矿、石英、天然树脂、木化石各 10 份。经验还差得多，就轮采工房常用料，缺什么补什么。',
    en: 'Set aside 10 each of palm logs, iron ore, quartz, resin and wood opals. If you still need experience, gather the materials your workshop uses most.',
    ja: 'パーム原木、鉄鉱、クォーツ、天然樹脂、ウッドオパールを各10個。経験値が足りなければ、工房の不足素材を優先して採集します。',
    ko: '야자나무 원목, 철 광석, 석영, 천연수지, 목단백석을 10개씩 준비하세요. 경험치가 더 필요하면 공방에 부족한 재료부터 채집합니다.',
    fr: 'Prévoyez 10 rondins de palmier, 10 minerais de fer, 10 quartz, 10 résines et 10 bois opalisés. Complétez votre expérience en récoltant pour les fabriques.',
    de: 'Je 10 Palmenholzscheite, Eisenerze, Quarz, Naturharz und Holzopale bereitlegen. Für weitere Erfahrung die knappen Materialien der Ateliers sammeln.'
  }),
  'island.guideTip11': msg({
    zh: '检查每周挑战的采集和出货进度，快结算时优先补没做完的那项。新种子按订单需要再换。',
    en: 'Check both weekly challenges. Finish any remaining gathering or shipping before the weekly reset. Buy new seeds only for orders you plan to make.',
    ja: '週の切り替え前に攻略手帳の採集と出荷を確認。新しい種は必要な分だけ交換します。',
    ko: '주간 초기화 전에 도전수첩의 채집과 출하를 확인하세요. 새 씨앗은 예정된 생산에 필요한 만큼만 교환하세요.',
    fr: 'Vérifiez les objectifs de récolte et d’expédition avant la fin de semaine. Achetez seulement les graines prévues pour vos commandes.',
    de: 'Vor dem Wochenwechsel die Sammel- und Versandziele prüfen. Neues Saatgut nur für geplante Aufträge kaufen.'
  }),
  'island.guideTitle12': msg({
    zh: '调查山脉，进洞先采石炭',
    en: 'Open Mountain Hollow and mine coal',
    ja: '洞窟を開き、石炭から集める',
    ko: '동굴을 열고 석탄부터 캐기',
    fr: 'Ouvrir la grotte et extraire du charbon',
    de: 'Höhle öffnen und Steinkohle abbauen'
  }),
  'island.guideAction12': msg({
    zh: '跟猫耳小员接「调查小岛的传闻」，调查山脉后找探险小员，做碎岩设备交付。开洞后先备石炭 44 份，供下一级钢锤、木屋和两座仓库使用。',
    en: 'Follow Delightful Discovery, inspect the mountain and give the spelunking tools to the digger. Gather 44 coal in the cave for the hammer, cabin and two granaries at rank 13.',
    ja: '山を調査して洞窟用の道具を作り、担当者に渡します。次のハンマー、ホール、グラナリー2棟に必要な石炭44を先に集めます。',
    ko: '산을 조사하고 암석 분쇄기를 만들어 전달하세요. 동굴에서 다음 단계 강철 망치, 회관, 저장고 2곳에 필요한 석탄 44개부터 캐세요.',
    fr: 'Explorez la montagne et livrez les outils de forage. Récoltez d’abord 44 charbons pour le marteau, la hutte et les deux granges du rang suivant.',
    de: 'Den Berg untersuchen und die Felsbrecher-Ausstattung abgeben. In der Höhle zuerst 44 Steinkohle für Stahlhammer, Hütte und beide Kornkammern sammeln.'
  }),
  'island.guideTip12': msg({
    zh: '升到 12 级、开洞这两个目标各给 7,000 蓝票，记得分别领取。用发泡水和灯火茸排产，把石炭留给改建。',
    en: 'Reaching rank 12 and opening the cave each award 7,000 cowries. Use effervescent water and glimshrooms for production and save coal for upgrades.',
    ja: 'ランク12到達と洞窟開放で各7,000青船貨。工房はソーダ水とトモシビダケを使い、石炭を改築に回します。',
    ko: '12랭크 달성과 동굴 개방 보상은 각각 7,000청선화입니다. 탄산수와 등불버섯으로 생산해 석탄을 아끼세요.',
    fr: 'Le rang 12 et l’ouverture de la grotte rapportent chacun 7 000 assignats. Utilisez eau pétillante et agarics luisants pour préserver le charbon.',
    de: 'Stufe 12 und das Öffnen der Höhle bringen je 7.000 Kauris. Sprudelwasser und Leuchtpilze verarbeiten, um die Kohle für den Ausbau zu sparen.'
  }),
  'island.guideTitle13': msg({
    zh: '先做钢锤，地面和洞内分两趟采',
    en: 'Craft the steel hammer and gather on both maps',
    ja: 'ハンマーを作り、地上と洞窟で採集',
    ko: '강철 망치를 만들고 지상과 동굴 순회',
    fr: 'Utiliser le marteau en acier sur les deux cartes',
    de: 'Mit dem Stahlhammer beide Gebiete absuchen'
  }),
  'island.guideAction13': msg({
    zh: '先用 4 份石炭做好钢锤。地表采灵银矿、大理石，洞内采幻影石。木屋和两座仓库升 IV 后，继续备 14 级三间工房的材料。',
    en: 'Use 4 coal to make the steel hammer. Mine mythril and marble on the surface, then spectrine underground. Renovate the cabin and both granaries to IV and stock the next three workshop upgrades.',
    ja: '石炭4でハンマーを作り、地上で霊銀鉱と大理石、洞窟で幻影石を採集。ホールとグラナリー2棟をIVにしたら、工房3棟分を集めます。',
    ko: '석탄 4개로 강철 망치를 만들고 지상에서 미스릴과 대리석, 동굴에서 환영석을 모으세요. 회관과 저장고 2곳을 4단계로 올리고 공방 3곳의 재료를 준비합니다.',
    fr: 'Fabriquez le marteau avec 4 charbons. Récoltez mithril et marbre en surface, puis spectrite dans la grotte. Passez la hutte et les deux granges au palier IV. Préparez les trois fabriques.',
    de: 'Mit 4 Steinkohle den Stahlhammer herstellen. Oben Mithrilerz und Marmor, unten Spektrinit sammeln. Hütte und beide Kornkammern auf IV bringen und Material für drei Ateliers vorbereiten.'
  }),
  'island.guideTip13': msg({
    zh: '第 4 间工房要另留 3 颗石榴石原石。两仓升 IV 验收后，各派一次森林就能凑齐仓库 V 的 10 根云杉原木。',
    en: 'Save 3 raw garnets for workshop 4. Once both granaries are at IV, one trip each to Wild Woods gives the 10 spruce logs for Granary V.',
    ja: '新しい工房にガーネット原石3を確保。グラナリーIVの2棟を各1回森林へ送れば、Vに必要なスプルース原木10が揃います。',
    ko: '새 공방에 석류석 원석 3개를 남기세요. 4단계 저장고 2곳에서 삼림으로 한 번씩 보내면 5단계용 가문비나무 원목 10개가 모입니다.',
    fr: 'Gardez 3 grenats pour la quatrième fabrique. Une sortie dans les bois par grange IV suffit pour les 10 rondins d’épicéa du palier V.',
    de: '3 Rohgranate für das vierte Atelier aufheben. Mit beiden Kornkammern IV je einmal in den Wald reisen lassen. Das ergibt die 10 Fichtenholzscheite für Stufe V.'
  }),
  'island.guideTitle14': msg({
    zh: '把前三间工房都升到 IV',
    en: 'Renovate the first three workshops to IV',
    ja: '先に建てた工房3棟をIVへ',
    ko: '기존 공방 3곳을 4단계로',
    fr: 'Passer les trois fabriques au palier IV',
    de: 'Die ersten drei Ateliers auf IV bringen'
  }),
  'island.guideAction14': msg({
    zh: '三间合计要大理石 45、石炭 45、铁矿 30、原木 30、幻影石 30。材料足够就并行开工。下一趟顺手备齐 15 级两套人偶设备。',
    en: 'For all three, gather 45 marble, 45 coal, 30 iron ore, 30 logs and 30 spectrine. Start upgrades in parallel, then stock the two sets of mammet tools for rank 15.',
    ja: '3棟で大理石45、石炭45、鉄鉱30、原木30、幻影石30。並行して着工し、ランク15の魔法人形用の道具2組を用意します。',
    ko: '대리석 45, 석탄 45, 철 광석 30, 원목 30, 환영석 30이 필요합니다. 동시에 공사를 시작하고 15랭크 마법인형 장비 두 종류를 준비하세요.',
    fr: 'Réunissez 45 marbres, 45 charbons, 30 minerais de fer, 30 rondins et 30 spectrites. Lancez les travaux en parallèle et préparez les deux outils de taille réduite du rang 15.',
    de: '45 Marmor, 45 Steinkohle, 30 Eisenerze, 30 Holzscheite und 30 Spektrinit sammeln. Die Arbeiten parallel starten und die beiden Ausstattungen für Stufe 15 vorbereiten.'
  }),
  'island.guideTip14': msg({
    zh: '留 3,000 蓝票给下一级开地。新工房要从 I 级建起，低级原木、石灰岩、麻和黏土也别清空。',
    en: 'Reserve 3,000 cowries for the next expansion. The new workshop starts at I, so keep ordinary logs, limestone, hemp and clay too.',
    ja: '次の整地に3,000青船貨。新たな工房はIから建てるので、原木、石灰岩、麻、粘土も残します。',
    ko: '다음 부지 비용 3,000청선화를 남겨 두세요. 새 공방은 1단계부터 지으니 원목, 석회암, 마, 점토도 남겨 두세요.',
    fr: 'Gardez 3 000 assignats pour le terrain. La nouvelle fabrique commence au palier I. Conservez aussi rondins, calcaire, chanvre et argile.',
    de: '3.000 Kauris für die nächste Fläche sparen. Das neue Atelier beginnt bei I. Auch Holzscheite, Kalkstein, Hanf und Lehm aufbewahren.'
  }),
  'island.guideTitle15': msg({
    zh: '第四间工房和洞内扩建一起做',
    en: 'Build workshop 4 and extend the cave',
    ja: '工房4棟目の建築中に洞窟を拡張',
    ko: '네 번째 공방 건설과 동굴 확장',
    fr: 'Agrandir la grotte pendant les travaux',
    de: 'Beim Bau des vierten Ateliers die Höhle erweitern'
  }),
  'island.guideAction15': msg({
    zh: '找 6 号花 3,000 蓝票开地，建第 5 座地标。第 4 间工房从 I 逐级升至 IV，每次完工点门牌。等施工时切到游戏内的洞内地图找感叹号，交真厉害级魔法人偶用碎岩设备开富矿区。',
    en: 'Pay Pathfinder VI 3,000 cowries, build landmark 5 and take workshop 4 from I to IV, inspecting each tier. During construction, switch the in-game map to the cave, find the quest marker and turn in the upgraded spelunking tools.',
    ja: '6号に3,000青船貨で整地を依頼し、5つ目のランドマークを建設。工房4棟目をIからIVまで毎回看板で確認します。待ち時間に洞窟の地図の「！」へ改良した道具を届けます。',
    ko: '6호에게 3,000청선화를 내고 다섯 번째 명소를 지으세요. 공방을 1단계부터 4단계까지 올리며 매번 표지판을 확인합니다. 공사 중 동굴 지도에서 느낌표를 찾아 새 암석 분쇄기를 전달하세요.',
    fr: 'Payez 3 000 assignats au nº 6. Ajoutez le cinquième monument et faites passer la quatrième fabrique de I à IV en inspectant chaque panneau. Sur la carte de la grotte, rejoignez le point d’exclamation et livrez les outils de forage supérieurs.',
    de: 'Nr. 6 mit 3.000 Kauris beauftragen und das fünfte Wahrzeichen errichten. Das vierte Atelier von I bis IV nach jeder Stufe am Schild abnehmen. In der Zwischenzeit auf der Höhlenkarte das Ausrufezeichen aufsuchen und die verbesserte Ausstattung abgeben.'
  }),
  'island.guideTip15': msg({
    zh: '第 4 间工房升 III 要另用 3 颗石榴石原石。填满用地、扩建山洞两个目标各给 7,000 蓝票。现在就能囤黄铜矿和鹰眼砂。',
    en: 'Tier III for workshop 4 takes 3 more raw garnets. Filling the plots and expanding the cave each award 7,000 cowries. Stock yellow copper ore and hawk’s eye sand now.',
    ja: '工房IIIにガーネット原石がさらに3個必要。全区画の建築と洞窟拡張で各7,000青船貨。黄銅鉱と鷹目砂を集め始めましょう。',
    ko: '새 공방의 3단계에 석류석 원석 3개가 더 필요합니다. 모든 부지 완성과 동굴 확장으로 각각 7,000청선화를 받습니다. 황동 광석과 응안사를 모으세요.',
    fr: 'Il faut 3 grenats de plus pour la fabrique III. Les parcelles remplies et la grotte agrandie rapportent 7 000 assignats chacune. Préparez cuivre jaune et sable d’œil-de-faucon.',
    de: 'Für Atelier III weitere 3 Rohgranate reservieren. Alle Flächen zu bebauen und die Höhle zu erweitern bringt jeweils 7.000 Kauris. Jetzt Kupferkies und Falkenaugensand sammeln.'
  }),
  'island.guideTitle16': msg({
    zh: '先采富矿区，给满级改建打底',
    en: 'Build stock for the last upgrades',
    ja: '拡張した洞窟で最終改築に備える',
    ko: '새 광맥에서 마지막 확장 준비',
    fr: 'Préparer les dernières rénovations',
    de: 'In der erweiterten Höhle Vorräte anlegen'
  }),
  'island.guideAction16': msg({
    zh: '本级没有新的建筑档位。给工具和木屋先备鹰眼砂 6、灵银矿 19、天然树脂 3、铁矿 3、石炭 3。17 至 19 级三批建筑共用黄铜矿 105，趁补经验分批采。',
    en: 'There is no new building tier. Gather 6 hawk’s eye sand, 19 mythril ore, 3 resin, 3 iron ore and 3 coal. The final three ranks of construction need 105 yellow copper ore in total.',
    ja: '鷹目砂6、霊銀鉱19、天然樹脂3、鉄鉱3、石炭3を用意。ランク17～19の改築で合計105必要な黄銅鉱も集めます。',
    ko: '응안사 6, 미스릴 19, 천연수지 3, 철 광석 3, 석탄 3을 준비하세요. 17~19랭크 건설에 합계 105개가 필요한 황동 광석도 미리 모으세요.',
    fr: 'Réservez 6 sables d’œil-de-faucon, 19 minerais de mithril, 3 résines, 3 minerais de fer et 3 charbons. Les travaux des rangs 17 à 19 demandent 105 minerais de cuivre jaune en tout.',
    de: '6 Falkenaugensand, 19 Mithrilerze, 3 Naturharz, 3 Eisenerze und 3 Steinkohle bereitlegen. Für die Bauten auf Stufe 17 bis 19 insgesamt 105 Kupferkies sammeln.'
  }),
  'island.guideTip16': msg({
    zh: '先凑齐 10 根云杉原木，再让两座 IV 级仓库都派溪流。各跑两次正好拿到 20 颗石榴石原石，够 19 级四间工房用。',
    en: 'Secure 10 spruce logs, then dispatch both tier IV granaries to Fatal Falls twice each. This gives the 20 raw garnets for all four workshops at rank 19.',
    ja: 'スプルース原木10を確保したらグラナリーIVの2棟を各2回渓流へ。工房4棟に必要なガーネット原石20が揃います。',
    ko: '가문비나무 원목 10개를 모은 뒤 4단계 저장고 두 곳에서 시냇물로 두 번씩 보내면 공방 4곳에 필요한 석류석 원석 20개가 모입니다.',
    fr: 'Après les 10 rondins d’épicéa, envoyez deux fois chacune des deux équipes des granges IV au ruisseau. Vous aurez les 20 grenats bruts pour les quatre fabriques.',
    de: 'Nach 10 Fichtenholzscheiten beide Kornkammern IV je zweimal zum Strom schicken. Das ergibt 20 Rohgranate für die vier Ateliers.'
  }),
  'island.guideTitle17': msg({
    zh: '先做秘银鹤嘴锄，再做凿子',
    en: 'Make the mythril pickaxe before the chisel',
    ja: 'つるはしの次にノミを作る',
    ko: '미스릴 곡괭이를 만든 뒤 끌 제작',
    fr: 'Fabriquer la pioche en mithril puis le burin',
    de: 'Mithril-Spitzhacke vor dem Meißel herstellen'
  }),
  'island.guideAction17': msg({
    zh: '先用秘银鹤嘴锄采金矿 4、翠银沙 3，配合石炭和鹰眼砂做凿子，才能采水晶层。第一批水晶层 15 份给木屋 V，下一批 30 份给两座仓库。',
    en: 'Use the mythril pickaxe to gather 4 gold ore and 3 durium sand. Add coal and hawk’s eye sand to craft the chisel and gather crystal formations. Keep 15 for Cabin V and 30 more for the granaries.',
    ja: '霊銀のつるはしで金鉱4と翠銀砂3を採集。石炭と鷹目砂を加えてノミを作り、クリスタル層を採集します。ホールVに15、その次のグラナリーに30を用意します。',
    ko: '미스릴 곡괭이로 금 광석 4개와 취은 모래 3개를 캐고, 석탄과 응안사를 더해 끌을 만드세요. 크리스탈층 15개는 회관, 다음 30개는 저장고에 씁니다.',
    fr: 'Extrayez 4 minerais d’or et 3 sables de durium à la pioche. Ajoutez charbon et sable d’œil-de-faucon pour le burin. Récoltez 15 cristaux pour la hutte V, puis 30 pour les granges.',
    de: 'Mit der Spitzhacke 4 Golderze und 3 Duriumsand gewinnen. Mit Steinkohle und Falkenaugensand den Meißel herstellen. Erst 15 Kristallformationen für Hütte V sammeln, dann 30 für die Kornkammern.'
  }),
  'island.guideTip17': msg({
    zh: '木屋、仓库和工房升 V 共需水晶层 105。按 15、30、60 分三批交，先避开消耗水晶层的工房商品。',
    en: 'The final cabin, granary and workshop upgrades take 105 crystal formations altogether. Spend them in batches of 15, 30 and 60. Avoid using them in orders for now.',
    ja: 'クリスタル層は合計105。15、30、60の順で改築に使い、確保できるまで工房での消費は控えます。',
    ko: '최종 업그레이드에 크리스탈층 총 105개가 필요합니다. 15개, 30개, 60개 순으로 쓰고 그동안 공방에서는 아끼세요.',
    fr: 'Il faut 105 cristaux au total pour les paliers V. Utilisez-les par lots de 15, 30 puis 60. Évitez les productions qui en consomment.',
    de: 'Insgesamt werden 105 Kristallformationen benötigt. In Etappen von 15, 30 und 60 verbauen und vorerst nicht in Aufträgen einsetzen.'
  }),
  'island.guideTitle18': msg({
    zh: '双仓升到 V，继续派溪流',
    en: 'Finish both granaries to improve the last expeditions',
    ja: 'グラナリー2棟をVにして渓流へ',
    ko: '저장고 2곳을 5단계로 올리고 시냇물 파견',
    fr: 'Terminer les deux granges V et viser le ruisseau',
    de: 'Beide Kornkammern auf V ausbauen'
  }),
  'island.guideAction18': msg({
    zh: '两座仓库升 V 共用云杉原木 10、水晶层 30、黄铜矿 30、花岗岩 20、黏土 20。验收后看库存，石榴石原石没到 20 就继续派溪流。',
    en: 'Both granaries need 10 spruce logs, 30 crystal formations, 30 yellow copper ore, 20 leucogranite and 20 clay. Inspect them and keep sending teams to Fatal Falls until you have 20 raw garnets.',
    ja: 'スプルース原木10、クリスタル層30、黄銅鉱30、花崗岩20、粘土20で2棟を改築。看板確認後、ガーネット原石20まで渓流を続けます。',
    ko: '가문비나무 원목 10, 크리스탈층 30, 황동 광석 30, 화강암 20, 점토 20을 모아 업그레이드하세요. 표지판 확인 후 석류석 원석 20개까지 시냇물로 보내세요.',
    fr: 'Pour les deux, réservez 10 rondins d’épicéa, 30 cristaux, 30 minerais de cuivre jaune, 20 granites et 20 argiles. Vérifiez les panneaux et visez le ruisseau jusqu’à 20 grenats bruts.',
    de: 'Für beide zusammen 10 Fichtenholzscheite, 30 Kristallformationen, 30 Kupferkies, 20 Granit und 20 Lehm sammeln. Nach der Abnahme weiter zum Strom schicken, bis 20 Rohgranate vorhanden sind.'
  }),
  'island.guideTip18': msg({
    zh: '开始种西瓜和甜新薯，配合已有作物做高价值长单。还没收成就用旧配方，别让 4 间工房空转。',
    en: 'Plant watermelon and sweet popoto for longer, higher-value orders. Use earlier recipes while the crops grow so that all four workshops stay busy.',
    ja: 'スイカとスイートポポトを植え、長時間の製品に使います。収穫までは従来の素材で工房4棟を動かします。',
    ko: '수박과 달콤포포토를 심고 장시간 제품에 쓰세요. 수확 전에는 기존 재료로 공방 4곳을 가동하세요.',
    fr: 'Plantez pastèques et popotos douces pour les commandes longues. En attendant la récolte, gardez les quatre fabriques actives avec les recettes précédentes.',
    de: 'Paradieswassermelonen und Paradiessüßtoffeln für lange Aufträge anbauen. Bis zur Ernte alle vier Ateliers mit bisherigen Rezepten beschäftigen.'
  }),
  'island.guideTitle19': msg({
    zh: '四间工房冲 V，领取最后的开拓奖励',
    en: 'Finish all four workshops and claim the final vision',
    ja: '工房4棟をVにして最後の目標を達成',
    ko: '공방 4곳을 5단계로 올리고 보상 받기',
    fr: 'Achever les quatre fabriques V',
    de: 'Alle vier Ateliers auf V fertigstellen'
  }),
  'island.guideAction19': msg({
    zh: '每间工房 V 要 5 颗石榴石原石。4 间共备 20 颗，另加水晶层 60、黄铜矿 60、灵银矿 40、黏土 40。逐间验收，核对木屋和双仓也已到 V。',
    en: 'Each Workshop V needs 5 raw garnets. For four, prepare 20 garnets, 60 crystal formations, 60 yellow copper ore, 40 mythril ore and 40 clay. Inspect every building and check the cabin and both granaries are at V.',
    ja: '工房1棟にガーネット原石5個。4棟分の20個に加え、クリスタル層60、黄銅鉱60、霊銀鉱40、粘土40を用意。ホールとグラナリーもVか確認します。',
    ko: '공방마다 석류석 원석 5개가 필요합니다. 4곳에 총 20개와 크리스탈층 60, 황동 광석 60, 미스릴 40, 점토 40을 준비하세요. 회관과 저장고도 5단계인지 확인하세요.',
    fr: 'Comptez 5 grenats bruts par fabrique, soit 20 grenats, 60 cristaux, 60 minerais de cuivre jaune, 40 minerais de mithril et 40 argiles en tout. Vérifiez aussi la hutte et les deux granges V.',
    de: 'Je Atelier 5 Rohgranate einplanen. Für alle vier 20 Rohgranate, 60 Kristallformationen, 60 Kupferkies, 40 Mithrilerze und 40 Lehm bereithalten. Auch Hütte und Kornkammern auf V prüfen.'
  }),
  'island.guideTip19': msg({
    zh: '所有建筑升满可领 7,000 蓝票，再靠生产和采集补到 20 级。猫耳小员委托给的是另一种票据。只赚蓝票时，不必为委托牺牲高收益排班。',
    en: 'Claim 7,000 cowries for upgrading all buildings. Reach rank 20 through production and gathering. Felicitous Tokens are a separate currency. Skip favors if cowries are your only goal.',
    ja: '全棟の最終改築で7,000青船貨。生産と採集で20まで上げます。特別な依頼の報酬は別通貨なので、青船貨だけが目的なら通常の高収益な予定を優先します。',
    ko: '모든 건물의 최종 업그레이드로 7,000청선화를 받습니다. 생산과 채집으로 20랭크를 달성하세요. 특별 의뢰 보상은 별도 화폐이므로 청선화만 원하면 수익 높은 일정을 우선하세요.',
    fr: 'Les bâtiments au maximum rapportent 7 000 assignats. Atteignez le rang 20 par la production et la récolte. Les commandes spéciales donnent une autre monnaie. Pour les assignats, privilégiez les journées rentables.',
    de: 'Für alle vollständig ausgebauten Gebäude 7.000 Kauris abholen. Stufe 20 durch Produktion und Sammeln erreichen. Sonderaufträge geben eine eigene Währung. Für Kauris lohnen sich ertragreiche reguläre Aufträge.'
  }),
  'island.guideTitle20': msg({
    zh: '每周先看供需，再排高价长单',
    en: 'Check supply before scheduling high-value crafts',
    ja: '需給を見て高額品を組み込む',
    ko: '수급을 확인하고 고가 제품 배치',
    fr: 'Vérifier l’offre avant les grosses commandes',
    de: 'Angebot prüfen und teure Aufträge verketten'
  }),
  'island.guideAction20': msg({
    zh: '每周先设两个休息日。工作日前段用同类不同商品接力积累干劲，后段把高人气、供给少的长单放在组合位。每天看一次供需，过剩就换品。',
    en: 'Set two rest days each week. Build groove with short linked orders, then put popular long crafts in short supply into bonus slots. Recheck supply each day and rotate away from oversupplied items.',
    ja: '毎週休みを2日設定し、序盤は短時間の同分類の別製品を連続させ、後半は人気が高く供給の少ない長時間製品をボーナス枠に。供給過多なら翌日の予定を変更します。',
    ko: '매주 휴일을 이틀 정하세요. 초반에는 같은 분류의 다른 제품을 짧게 이어 만들고 후반에는 인기 높고 공급이 적은 장시간 제품에 보너스를 붙이세요. 공급이 넘치면 제품을 바꾸세요.',
    fr: 'Fixez deux jours de repos. Enchaînez des produits courts et différents de même catégorie. Réservez les bonus aux produits longs, populaires et peu disponibles. Changez de produit en cas de surplus.',
    de: 'Pro Woche zwei Ruhetage setzen. Erst kurze, unterschiedliche Produkte derselben Kategorie verbinden. Später lange, beliebte und knappe Artikel auf Bonusplätze setzen. Das Angebot täglich prüfen und bei Überschuss wechseln.'
  }),
  'island.guideTip20': msg({
    zh: '建筑全升完后，按工房缺口调整远征，对比成品收入与远征、代管花费。先看净赚多少蓝票，再决定是否接委托。',
    en: 'Once all upgrades are done, send teams for materials your workshops actually need. Subtract expedition and care fees from sales before deciding whether to take favors.',
    ja: '改築後は工房に必要な素材を探索で補い、売上から探索と管理の費用を引いて、手元に残る青船貨を比較します。',
    ko: '건설이 끝나면 공방에 필요한 재료 위주로 탐험을 보내세요. 매출에서 탐험과 위탁 관리 비용을 뺀 순수익을 기준으로 의뢰를 결정하세요.',
    fr: 'Après les travaux, envoyez les équipes chercher ce qui manque aux fabriques. Déduisez les frais d’expédition et d’entretien des ventes pour comparer les gains nets.',
    de: 'Nach dem Ausbau die Expeditionen am Materialbedarf der Ateliers ausrichten. Bei der Planung die Kosten für Reisen und Betreuung von den Einnahmen abziehen.'
  }),
}
