"""
ai/training/assimilation.py
===========================
Módulo de assimilação acelerada pós-partida contra humanos.
Executa mini-ciclos de treinamento priorizado (PER) imediatamente após o término
de duelos contra jogadores humanos, permitindo que a rede neural incorpore as
novas jogadas e correções táticas antes do próximo confronto.
"""

import os
import time
import json
import threading
from typing import Dict, Any, Optional

from ai.logger import get_logger
from ai.experience_collector import file_lock

logger = get_logger("assimilation")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_DEFAULT_DATA_DIR = os.path.join(BASE_DIR, "data")
_DEFAULT_STATUS_FILE = os.path.join(_DEFAULT_DATA_DIR, ".human_assimilation.json")
_PROD_TEACHER_CKPT = os.path.abspath(os.path.join(_DEFAULT_DATA_DIR, "checkpoints", "teacher_latest.pt"))

DATA_DIR = _DEFAULT_DATA_DIR
STATUS_FILE = _DEFAULT_STATUS_FILE


def _resolve_status_file() -> str:
    if os.path.abspath(STATUS_FILE) != os.path.abspath(_DEFAULT_STATUS_FILE):
        return STATUS_FILE
    if os.path.abspath(DATA_DIR) != os.path.abspath(_DEFAULT_DATA_DIR):
        return os.path.join(DATA_DIR, ".human_assimilation.json")
    return STATUS_FILE


def _resolve_teacher_checkpoint(settings_obj) -> str:
    teacher_ckpt = getattr(settings_obj, "teacher_checkpoint", _PROD_TEACHER_CKPT)
    is_untouched = os.path.abspath(teacher_ckpt) in (
        _PROD_TEACHER_CKPT,
        os.path.abspath(os.path.join("data", "checkpoints", "teacher_latest.pt")),
    )
    if is_untouched:
        env_ckpt_dir = os.environ.get("FAB_CHECKPOINT_DIR")
        if env_ckpt_dir:
            return os.path.join(env_ckpt_dir, "teacher_latest.pt")
        if os.path.abspath(DATA_DIR) != os.path.abspath(_DEFAULT_DATA_DIR) and DATA_DIR != "data":
            return os.path.join(DATA_DIR, "checkpoints", "teacher_latest.pt")
    return teacher_ckpt


def _atomic_json_save(data: Dict[str, Any], filepath: str, indent: int = 2) -> None:
    os.makedirs(os.path.dirname(filepath) or ".", exist_ok=True)
    temp_file = f"{filepath}.tmp"
    with open(temp_file, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=indent)
    os.replace(temp_file, filepath)


atomic_json_save = _atomic_json_save


def get_assimilation_status() -> Dict[str, Any]:
    """
    Retorna o status atual de assimilação neural pós-partida.
    Estrutura:
      {
        "status": "idle" | "assimilating" | "completed" | "error",
        "room_id": str,
        "started_at": float,
        "finished_at": float,
        "message": str,
        "final_loss": float
      }
    """
    status_file = _resolve_status_file()
    if not os.path.exists(status_file):
        return {"status": "idle"}
    try:
        with open(status_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        # Proteção contra status travado (timeout de 90 segundos)
        if data.get("status") == "assimilating":
            started = data.get("started_at", 0)
            if time.time() - started > 90:
                data["status"] = "idle"
                data["message"] = "Assimilação expirou (timeout)."

        return data
    except Exception as e:
        logger.warning(f"Erro ao ler status de assimilação: {e}")
        return {"status": "idle"}


def clear_assimilation_status():
    """Reseta o status de assimilação para idle."""
    try:
        atomic_json_save({"status": "idle", "timestamp": time.time()}, _resolve_status_file())
    except Exception as e:
        logger.warning(f"Erro ao resetar status de assimilação: {e}")


def _run_assimilation_job(room_id: str, bot_player_id: int, winner_id: int):
    """Executa a assimilação em background thread."""
    status_file = _resolve_status_file()
    try:
        import torch
        import torch.nn.functional as F
        from config.settings import SETTINGS
        from ai.experience_collector import get_global_buffer
        from ai.model import create_model, get_device, atomic_torch_save

        dev = get_device()
        buffer = get_global_buffer(SETTINGS.buffer_capacity)

        ingested = 0
        trajectories_dir = os.path.join(DATA_DIR, "trajectories")
        if os.path.exists(trajectories_dir):
            try:
                ingested = buffer.ingest_trajectories(trajectories_dir, save_before_delete=True)
            except Exception as e:
                logger.warning(f"[Assimilation] Falha ao ingerir trajetórias: {e}")

        if len(buffer) < 8:
            logger.info("[Assimilation] Buffer insuficiente para treino imediato (< 8 amostras).")
            atomic_json_save({
                "status": "completed",
                "room_id": str(room_id),
                "finished_at": time.time(),
                "message": "Partida registrada no Replay Buffer (amostras insuficientes para treino em lote).",
                "final_loss": 0.0
            }, status_file)
            return

        logger.info(f"[Assimilation] Iniciando assimilação pós-partida (Sala #{room_id}, Dispositivo: {dev})...")
        teacher_ckpt = _resolve_teacher_checkpoint(SETTINGS)
        model, _ = create_model(checkpoint_path=teacher_ckpt, device=dev)
        model.train()

        steps = getattr(SETTINGS, "human_post_match_training_steps", 10)
        batch_size = min(128, len(buffer))
        lr = 5e-5  # Fine-tuning rate conservador para assimilação suave
        optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)

        last_loss = 0.0
        for step in range(steps):
            states_b, policies_b, values_b, is_weights_b, aux_targets = buffer.sample_batch(
                batch_size=batch_size,
                device=dev,
                prioritized=True,
                return_is_weights=True,
                return_aux=True,
            )

            optimizer.zero_grad()
            has_ptr = aux_targets.get("has_pointer_data") if isinstance(aux_targets, dict) else None
            use_pointer = (
                has_ptr is not None
                and bool(has_ptr.any())
                and hasattr(model, "forward_pointer")
                and isinstance(aux_targets, dict)
                and "token_card_ids" in aux_targets
            )
            if use_pointer:
                ptr_mask = has_ptr.bool().to(states_b.device)
                leg_mask = ~ptr_mask
                act_counts_p = aux_targets["act_counts"][ptr_mask]
                logits_k, ptr_value, ptr_aux = model.forward_pointer(
                    token_card_ids=aux_targets["token_card_ids"][ptr_mask],
                    token_zones=aux_targets["token_zones"][ptr_mask],
                    token_owners=aux_targets["token_owners"][ptr_mask],
                    token_scalars=aux_targets["token_scalars"][ptr_mask],
                    global_vec=states_b[ptr_mask, :64],
                    act_kinds=aux_targets["act_kinds"][ptr_mask],
                    act_token_idxs=aux_targets["act_token_idxs"][ptr_mask],
                    act_features=aux_targets["act_features"][ptr_mask],
                    act_counts=act_counts_p,
                    return_aux=True,
                )
                k_dim = logits_k.size(-1)
                ptr_log_probs = F.log_softmax(logits_k.float(), dim=-1)
                arange_k = torch.arange(k_dim, device=logits_k.device).unsqueeze(0)
                valid_k_mask = arange_k < act_counts_p.to(device=logits_k.device, dtype=torch.long).view(-1, 1)
                target_p = policies_b[ptr_mask, :k_dim].float() * valid_k_mask.float()
                t_sum = target_p.sum(dim=-1, keepdim=True)
                has_target_p = (t_sum.squeeze(-1) > 1e-6).float()
                target_p = torch.where(t_sum > 1e-6, target_p / t_sum.clamp(min=1e-6), target_p)
                ptr_loss_policy = -(target_p * ptr_log_probs).sum(dim=-1) * has_target_p

                if bool(leg_mask.any()):
                    leg_logits, leg_value, leg_aux = model(states_b[leg_mask], return_aux=True)
                    leg_log_probs = F.log_softmax(leg_logits.float(), dim=-1)
                    leg_loss_policy = -(policies_b[leg_mask].float() * leg_log_probs).sum(dim=-1)
                    bsz = states_b.size(0)
                    out_dev = logits_k.device
                    ptr_mask_out, leg_mask_out = ptr_mask.to(out_dev), leg_mask.to(out_dev)
                    sample_loss_policy = torch.zeros(bsz, device=out_dev, dtype=torch.float32)
                    sample_loss_policy[ptr_mask_out] = ptr_loss_policy
                    sample_loss_policy[leg_mask_out] = leg_loss_policy
                    value_preds = torch.zeros((bsz, 1), device=out_dev, dtype=torch.float32)
                    value_preds[ptr_mask_out] = ptr_value.view(-1, 1).float()
                    value_preds[leg_mask_out] = leg_value.view(-1, 1).float()
                    aux_preds = {
                        "delta_hp": torch.zeros((bsz, 1), device=out_dev, dtype=torch.float32),
                        "turn_dmg": torch.zeros((bsz, 1), device=out_dev, dtype=torch.float32),
                    }
                    aux_preds["delta_hp"][ptr_mask_out] = ptr_aux["delta_hp"].view(-1, 1).float()
                    aux_preds["delta_hp"][leg_mask_out] = leg_aux["delta_hp"].view(-1, 1).float()
                    aux_preds["turn_dmg"][ptr_mask_out] = ptr_aux["turn_dmg"].view(-1, 1).float()
                    aux_preds["turn_dmg"][leg_mask_out] = leg_aux["turn_dmg"].view(-1, 1).float()
                else:
                    sample_loss_policy = ptr_loss_policy
                    value_preds = ptr_value.float()
                    aux_preds = {k: v.float() for k, v in ptr_aux.items()}
            else:
                policy_logits, value_preds, aux_preds = model(states_b, return_aux=True)
                log_probs = F.log_softmax(policy_logits, dim=-1)
                sample_loss_policy = -(policies_b * log_probs).sum(dim=-1)

            sample_loss_value = (value_preds.squeeze(-1) - values_b.squeeze(-1)) ** 2

            loss_policy = (is_weights_b * sample_loss_policy).mean()
            loss_value = (is_weights_b * sample_loss_value).mean()

            loss_aux_delta = F.mse_loss(aux_preds["delta_hp"].squeeze(-1), aux_targets["delta_hp"].squeeze(-1))
            loss_aux_dmg = F.mse_loss(aux_preds["turn_dmg"].squeeze(-1), aux_targets["turn_dmg"].squeeze(-1))
            aux_loss = 0.2 * (loss_aux_delta + loss_aux_dmg)

            total_loss = loss_policy + loss_value + aux_loss
            total_loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()

            last_loss = float(total_loss.item())

        if ingested > 0:
            buffer.save()

        # Salva o checkpoint atualizado atomicamente
        ckpt_path = os.path.join(DATA_DIR, "model_latest.pt")
        os.makedirs(os.path.dirname(ckpt_path) or ".", exist_ok=True)
        atomic_torch_save(model.state_dict(), ckpt_path)

        # Save to both paths so bot and orchestrator both see updated weights
        os.makedirs(os.path.dirname(teacher_ckpt) or ".", exist_ok=True)
        atomic_torch_save(model.state_dict(), teacher_ckpt)

        logger.info(f"[Assimilation] ✓ Assimilação concluída! {steps} passos de treino. Loss final: {last_loss:.4f}")

        # Notifica conclusão diretamente no log da sala do Talishar (se acessível)
        try:
            gamelog_path = os.path.join(BASE_DIR, "Talishar", "Games", str(room_id), "gamelog.txt")
            if os.path.exists(gamelog_path):
                done_msg = (
                    f"<span style='display:block;background:#14532d;border-left:4px solid #4ade80;padding:3px 6px;margin:2px 0;border-radius:4px;color:#4ade80;font-size:12px;'>"
                    f"✅ <b>[ASSIMILAÇÃO CONCLUÍDA!]</b> {steps} passos de treino finalizados (Loss: {last_loss:.4f}). "
                    f"Pesos de decisão atualizados com sucesso em <b>model_latest.pt</b>!</span>\n"
                )
                with open(gamelog_path, "a", encoding="utf-8") as gf:
                    gf.write(done_msg)
        except Exception:
            pass

        # Sincroniza samples_collected em training_metrics.json se o arquivo existir
        try:
            metrics_path = os.path.join(DATA_DIR, "training_metrics.json")
            if os.path.exists(metrics_path):
                with open(metrics_path, "r", encoding="utf-8") as mf:
                    mdata = json.load(mf)
                mdata["samples_collected"] = len(buffer)
                with open(metrics_path, "w", encoding="utf-8") as f:
                    json.dump(mdata, f, indent=2)
        except Exception:
            pass

        atomic_json_save({
            "status": "completed",
            "room_id": str(room_id),
            "finished_at": time.time(),
            "message": f"Partida assimilada com sucesso ({steps} passos, loss: {last_loss:.4f}). Pesos neurais atualizados!",
            "final_loss": round(last_loss, 4),
        }, status_file)

    except Exception as e:
        logger.error(f"[Assimilation] ❌ Falha na assimilação pós-partida: {e}", exc_info=True)
        atomic_json_save({
            "status": "error",
            "room_id": str(room_id),
            "finished_at": time.time(),
            "message": f"Erro durante a assimilação: {e}",
            "final_loss": 0.0,
        }, status_file)


def trigger_human_match_assimilation(room_id: str, bot_player_id: int, winner_id: int, wait: bool = True):
    """
    Dispara a assimilação da partida contra humano.
    Atualiza o arquivo de status para o Dashboard e executa a assimilação,
    garantindo que o processo não seja finalizado abruptamente antes do término do treino.
    """
    status_file = _resolve_status_file()
    status_data = {
        "status": "assimilating",
        "room_id": str(room_id),
        "started_at": time.time(),
        "message": f"A Rede Neural está assimilando as jogadas da Sala #{room_id} com treino prioritário...",
        "final_loss": 0.0,
    }
    os.makedirs(os.path.dirname(status_file) or ".", exist_ok=True)
    with open(status_file, "w", encoding="utf-8") as f:
        json.dump(status_data, f, indent=2)
    t = threading.Thread(
        target=_run_assimilation_job,
        args=(room_id, bot_player_id, winner_id),
        daemon=False,
        name=f"Assimilation-Room-{room_id}"
    )
    t.start()
    if wait:
        t.join(timeout=45.0)
