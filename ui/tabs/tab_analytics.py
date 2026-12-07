"""
ui/tabs/tab_analytics.py - Aba 6: Analytics & ELO por Deck.

Exibe o leaderboard de ELO por deck e herói, panorama global projetado vs partidas
ranqueadas estritas, histórico de rating ao longo do tempo, e controles de sincronização e reset.
"""

import json
import re
from collections import Counter
import pandas as pd
import streamlit as st
from stats_manager import (
    delete_deck_stat,
    reset_all_elos,
    reset_stats,
    sync_training_matches,
)
from stats.db import get_connection
from ui.helpers import get_cached_stats_data, get_total_training_games


@st.fragment()
def render_stats_leaderboard():
    """Fragmento que renderiza as tabelas, métricas e gráficos de ELO."""
    stats_data = get_cached_stats_data()
    tot_m = stats_data.get("total_matches", 0)

    # Obtém o total de partidas globais do motor (ex: 1.217)
    total_training_games = get_total_training_games()
    total_training_games = max(total_training_games, tot_m)

    with get_connection() as conn:
        df_dstats = pd.read_sql_query("SELECT * FROM hero_elo ORDER BY elo DESC", conn)
        cur = conn.cursor()
        cur.execute(
            "SELECT COUNT(*) AS m, SUM(CASE WHEN winner LIKE '👤%' THEN 1 ELSE 0 END) AS w "
            "FROM match_history WHERE p1_deck LIKE '👤 Humano%' AND winner NOT LIKE 'Anulada%'"
        )
        h_row = cur.fetchone()
        h_m = int(h_row["m"] or 0) if h_row else 0
        h_w = int(h_row["w"] or 0) if h_row else 0

    if not df_dstats.empty:
        col_hdr1, col_hdr2 = st.columns([2, 1])
        with col_hdr1:
            st.markdown("#### 🥇 Ranking de Competência por Deck / Herói")
        with col_hdr2:
            scope_options = [
                f"🌐 Todas as Partidas ({total_training_games:,})",
                f"🎯 Log ELO Verificado ({tot_m:,})",
            ]
            scope_mode = st.radio(
                "Escopo de Análise:",
                scope_options,
                index=0,
                key="elo_scope_radio",
                horizontal=True,
            )

        is_global_scope = scope_mode.startswith("🌐")
        scale_factor = (total_training_games / tot_m) if (tot_m > 0 and is_global_scope) else 1.0

        if is_global_scope and total_training_games > tot_m:
            st.caption(
                f"ℹ️ **Modo Panorama Global Ativo:** Exibindo a análise projetada sobre todas as **{total_training_games:,} partidas** "
                f"disputadas pelo motor de IA. O Win Rate % e o Rating ELO são calculados a partir da telemetria das **{tot_m} partidas ranqueadas**."
            )

        rows = []
        for _, row in df_dstats.iterrows():
            matches = row["matches"]
            wins = row["wins"]
            elo = row["elo"]
            wr = (wins / matches * 100) if matches > 0 else 0.0

            if is_global_scope and scale_factor > 1.0:
                disp_matches = round(matches * scale_factor)
                disp_wins = round(wins * scale_factor)
                disp_losses = max(0, disp_matches - disp_wins)
            else:
                disp_matches = matches
                disp_wins = wins
                disp_losses = row["losses"]

            rows.append({
                "Deck / Bot": row["deck_name"],
                "Rating ELO": elo,
                "Partidas": disp_matches,
                "Vitórias": disp_wins,
                "Derrotas": disp_losses,
                "Win Rate %": round(wr, 1),
            })
        
        df_display = pd.DataFrame(rows)
        st.dataframe(
            df_display,
            use_container_width=True,
            column_config={
                "Win Rate %": st.column_config.NumberColumn(
                    "Win Rate %",
                    format="%.1f%%",
                    help="Percentual de vitórias (ordenável numericamente)",
                ),
            },
        )

        # Opção de Excluir / Apagar Deck Específico do Ranking
        col_del1, col_del2 = st.columns([3, 1])
        with col_del1:
            deck_to_del = st.selectbox("🗑️ Selecionar Deck para Limpar do Ranking:", df_dstats["deck_name"].tolist(), key="del_deck_stat_sel")
        with col_del2:
            st.write("")
            if st.button("❌ Remover Deck do Ranking", use_container_width=True):
                if deck_to_del:
                    delete_deck_stat(deck_to_del)
                    get_cached_stats_data.clear()
                    st.toast(f"Estatísticas do deck '{deck_to_del}' removidas!", icon="🗑️")
                    st.rerun() if hasattr(st, "rerun") else st.experimental_rerun()
    else:
        st.info("Nenhuma partida registrada ainda para compor o ranking de ELO por deck.")

    st.divider()
    b1_wins = stats_data.get("bot1_wins", 0)
    b2_wins = stats_data.get("bot2_wins", 0)
    b1_elo = stats_data.get("bot1_elo", 1200)
    b2_elo = stats_data.get("bot2_elo", 1200)
    b1_wr = (b1_wins / tot_m * 100) if tot_m > 0 else 50.0
    b2_wr = (b2_wins / tot_m * 100) if tot_m > 0 else 50.0

    col_m1, col_m2, col_m3, col_m4, col_m5, col_m6 = st.columns(6)
    col_m1.metric("Partidas Totais (Motor)", f"{total_training_games:,}", "Treino / Auto-Play")
    col_m2.metric("Partidas Ranqueadas (ELO)", f"{tot_m:,}", "Telemetria Estrita")

    h_elo = 1200
    if not df_dstats.empty:
        h_mask = df_dstats["deck_name"].apply(lambda d: "Humano" in str(d) or bool(re.search(r"\([^)]+\)$", str(d))))
        h_df = df_dstats[h_mask]
        if not h_df.empty:
            tot_hm = h_df["matches"].sum()
            h_elo = int(round((h_df["elo"] * h_df["matches"]).sum() / tot_hm)) if tot_hm > 0 else int(round(h_df["elo"].mean()))
    h_wr = (h_w / h_m * 100) if h_m > 0 else 0.0

    col_m3.metric("👤 Seu ELO (Humano)", h_elo, f"{h_wr:.1f}% WR ({h_m} jogos)")
    col_m4.metric("Rating Global (Host)", b1_elo, f"{b1_wr:.1f}% WR")
    col_m5.metric("Rating Global (Join)", b2_elo, f"{b2_wr:.1f}% WR")
    col_m6.metric("Empates", stats_data.get("draws", 0))

    st.markdown("#### 📉 Evolução do Rating ELO por Deck")
    deck_elo_hist = stats_data.get("deck_elo_history", [])
    if len(deck_elo_hist) > 1:
        if len(deck_elo_hist) > 150:
            step = len(deck_elo_hist) // 150
            sampled_deck_elo = deck_elo_hist[::step]
            if deck_elo_hist[-1] != sampled_deck_elo[-1]:
                sampled_deck_elo.append(deck_elo_hist[-1])
        else:
            sampled_deck_elo = deck_elo_hist
        df_deck_elo = pd.DataFrame(sampled_deck_elo).set_index("match")
        st.line_chart(df_deck_elo)
    else:
        elo_hist = stats_data.get("elo_history", [])
        if len(elo_hist) > 1:
            if len(elo_hist) > 150:
                step = len(elo_hist) // 150
                sampled_elo = elo_hist[::step]
                if elo_hist[-1] != sampled_elo[-1]:
                    sampled_elo.append(elo_hist[-1])
            else:
                sampled_elo = elo_hist
            df_elo = pd.DataFrame(sampled_elo)[["match", "bot1_elo", "bot2_elo"]].set_index("match")
            df_elo.columns = ["Bot 1 (Host)", "Bot 2 (Join)"]
            st.line_chart(df_elo)
        else:
            st.info("ℹ️ A curva de evolução de ELO será desenhada conforme novas partidas ranqueadas forem disputadas (iniciando em 1200).")

    # ── Fidelidade do Simulador (Shadow Mode) ──
    try:
        with get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT card_id, diffs_json, confounded FROM shadow_steps")
            s_rows = cur.fetchall()
        total_steps = len(s_rows)
        if total_steps > 0:
            st.divider()
            st.markdown("#### 🪞 Fidelidade do Simulador (Shadow Mode)")
            confounded_steps = 0
            exact_clean = 0
            card_diffs: Counter = Counter()
            key_diffs: Counter = Counter()
            for r in s_rows:
                conf = int(r["confounded"] or 0)
                if conf == 1:
                    confounded_steps += 1
                    continue
                raw = r["diffs_json"] or "{}"
                if raw == "{}":
                    exact_clean += 1
                else:
                    try:
                        d_obj = json.loads(raw)
                        if isinstance(d_obj, dict) and d_obj:
                            card_diffs[str(r["card_id"] or "unknown")] += 1
                            for k in d_obj.keys():
                                key_diffs[k] += 1
                        else:
                            exact_clean += 1
                    except Exception:
                        pass
            clean_steps = total_steps - confounded_steps
            exact_pct = (exact_clean / clean_steps * 100.0) if clean_steps > 0 else 100.0
            conf_pct = (confounded_steps / total_steps * 100.0) if total_steps > 0 else 0.0

            sc1, sc2, sc3 = st.columns(3)
            sc1.metric("Passos Avaliados", f"{total_steps:,}", f"{clean_steps:,} limpos")
            sc2.metric("Fidelidade Exata (Limpos)", f"{exact_pct:.1f}%")
            sc3.metric("Ticks Confundidos", f"{conf_pct:.1f}%", f"{confounded_steps:,} passos")

            if card_diffs or key_diffs:
                dc1, dc2 = st.columns(2)
                with dc1:
                    if card_diffs:
                        st.caption("**Top Cartas Divergentes:** " + ", ".join(f"`{c}` ({n})" for c, n in card_diffs.most_common(5)))
                with dc2:
                    if key_diffs:
                        st.caption("**Top Chaves de Diff:** " + ", ".join(f"`{k}` ({n})" for k, n in key_diffs.most_common(5)))
    except Exception:
        pass


def render_tab_analytics():
    """Renderiza a Aba 6: Analytics & ELO por Deck."""
    col_st_hdr1, col_st_hdr2, col_st_hdr3 = st.columns([2.5, 1, 1.2])
    with col_st_hdr1:
        st.subheader("📈 Leaderboard de ELO & Desempenho por Deck")
    with col_st_hdr2:
        if st.button("🔄 Atualizar", key="btn_refresh_elo_data", use_container_width=True):
            get_cached_stats_data.clear()
            st.rerun() if hasattr(st, "rerun") else st.experimental_rerun()
    with col_st_hdr3:
        with st.popover("🎯 Resetar ELOs", use_container_width=True):
            st.markdown("##### 🎯 Resetar Ratings de ELO")
            st.caption(
                "Reinicia os ratings de todos os decks e bots para **1200** e zera o histórico de partidas "
                "para avaliar a progressão do novo modelo de rede neural."
            )
            if st.button(
                "⚠️ Confirmar Reset para 1200",
                key="btn_confirm_reset_elo_hdr",
                type="primary",
                use_container_width=True,
            ):
                reset_all_elos()
                get_cached_stats_data.clear()
                st.toast("Todos os ratings de ELO foram resetados para 1200!", icon="🎯")
                st.rerun() if hasattr(st, "rerun") else st.experimental_rerun()

    stats_data = get_cached_stats_data()
    deck_stats = stats_data.get("deck_stats", {})
    from stats_manager import get_hero_training_recommendations
    from ui.helpers import get_cached_saved_decks
    saved_decks = get_cached_saved_decks()
    recs = get_hero_training_recommendations(deck_stats, saved_decks)

    top_picks = recs.get("top_picks", [])
    if top_picks:
        with st.expander("🎯 Recomendações de Treino: Quais Heróis Jogar para a IA Aprender Mais Rápido?", expanded=True):
            st.caption(
                "A rede neural aprende de forma acelerada com suas decisões humanas. "
                "Para maximizar a evolução e cobrir pontos cegos da IA, priorize jogar com ou contra os heróis abaixo:"
            )
            col_recs = st.columns(min(len(top_picks), 4))
            for idx, rec in enumerate(top_picks[:4]):
                with col_recs[idx]:
                    st.markdown(f"**{rec['badge']}**")
                    st.markdown(f"##### {rec['deck']}")
                    st.caption(rec['reason'])
                    if rec.get('win_rate') is not None and rec.get('matches', 0) > 0:
                        st.write(f"📊 Win Rate do Bot: **{rec['win_rate']:.1f}%** ({rec['matches']} jogos)")

    render_stats_leaderboard()

    col_btn1, col_btn2, col_btn3 = st.columns([1.5, 1.2, 1.2])
    with col_btn1:
        stats_data = get_cached_stats_data()
        tot_m = stats_data.get("total_matches", 0)
        total_training_games = get_total_training_games()
        if total_training_games > tot_m:
            if st.button(
                f"⚡ Sincronizar Base ELO com Treino ({total_training_games:,})",
                key="btn_sync_elo_matches",
                use_container_width=True,
            ):
                sync_training_matches(total_training_games)
                get_cached_stats_data.clear()
                st.toast(
                    f"Estatísticas de ELO sincronizadas com todas as {total_training_games:,} partidas!",
                    icon="🎉",
                )
                st.rerun() if hasattr(st, "rerun") else st.experimental_rerun()
    with col_btn2:
        with st.popover("🎯 Resetar ELOs para 1200", use_container_width=True):
            st.markdown("##### 🎯 Reiniciar Avaliação de ELO")
            st.write(
                "Todos os decks permanecerão na tabela com ELO 1200 e métricas zeradas, "
                "permitindo avaliar uma nova curva de progressão limpa."
            )
            if st.button(
                "Confirmar Reset de ELO",
                key="btn_confirm_reset_elo_btm",
                type="primary",
                use_container_width=True,
            ):
                reset_all_elos()
                get_cached_stats_data.clear()
                st.toast("Ratings de ELO reiniciados para 1200!", icon="🎯")
                st.rerun() if hasattr(st, "rerun") else st.experimental_rerun()
    with col_btn3:
        with st.popover("🗑️ Limpar Banco de Dados", use_container_width=True):
            st.markdown("##### 🗑️ Reset Total da Telemetria")
            st.write("Apaga completamente o arquivo de estatísticas e rankings.")
            if st.button(
                "Confirmar Limpeza Total",
                key="btn_confirm_wipe_stats",
                type="secondary",
                use_container_width=True,
            ):
                reset_stats()
                get_cached_stats_data.clear()
                st.toast("Banco de dados de telemetria reiniciado!", icon="🗑️")
                st.rerun() if hasattr(st, "rerun") else st.experimental_rerun()
