from src.rag.retriever import retrieve_travel_knowledge


def _sources(query: str) -> set[str]:
    return set(retrieve_travel_knowledge(query, top_k=4)["sources"])


def test_rag_wuhan_low_budget():
    sources = _sources("我从武汉出发，周末两天想去吃东西，预算不高")
    assert {"13_武汉出发周末短途旅行推荐.md", "21_学生低预算旅行建议.md"} & sources


def test_rag_chengdu_food_easy():
    sources = _sources("我想去成都吃美食，行程不要太累")
    assert {"03_成都美食与休闲旅行攻略.md", "22_美食型旅行推荐规则.md"} & sources


def test_rag_shanghai_water_town_photo():
    sources = _sources("我从上海出发，周末想去江南水乡拍照")
    assert {"14_上海出发江浙沪周末游推荐.md", "23_拍照打卡型旅行推荐规则.md"} & sources


def test_rag_rainy_day():
    sources = _sources("下雨天还能怎么玩")
    assert "31_雨天旅行备选方案.md" in sources


def test_rag_solo_safety():
    sources = _sources("我一个人出去旅行需要注意什么")
    assert {"28_独自旅行安全与路线建议.md", "32_旅行安全与注意事项.md"} & sources


def test_rag_transport_too_many_cities():
    sources = _sources("两天去三个城市会不会太赶")
    assert "29_国内城市交通方式与时间估算规则.md" in sources


def test_rag_budget_800():
    sources = _sources("预算 800 元能不能玩两天")
    assert "30_旅行预算估算规则.md" in sources

