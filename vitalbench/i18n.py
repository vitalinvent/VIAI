from __future__ import annotations

import locale
import os
import re
from typing import Any

SUPPORTED_LANGUAGES = ("en", "ru", "de", "fr", "es", "pt", "it", "zh", "ja", "ko")

# Translation scope covers interactive navigation, result tables and summary headings.
# Test-detail messages produced by third-party runtimes remain in the runtime's language.
_TRANSLATIONS: dict[str, dict[str, str]] = {
    "en": {
        "app_title": "VIAI",
        "description": "Universal AI hardware benchmark: CPU / AI CPU / GPU / AI GPU / RAM / Storage / LLM / RAG / Vision / NPU",
        "main_menu": "MAIN MENU",
        "menu_quick": "Enter  Quick-medium benchmark + overall VIAISCORE (recommended)",
        "menu_extended": "2      Expanded research laboratory — full available test suite",
        "menu_large": "3      Large models / long generation / download selected model",
        "menu_stress": "4      Stress test (60 seconds; deliberate start)",
        "menu_matrix": "5      Show full test matrix and latest results",
        "menu_history": "6      Run history",
        "menu_submit": "7      Create anonymized ZIP; optionally POST it encrypted to VIAI API",
        "menu_exit": "0      Exit",
        "menu_prompt": "Selection [Enter=Quick + VIAISCORE]: ",
        "local_profile": "Local hardware profile",
        "os_arch": "OS: {os} | Architecture: {arch} | CPU threads: {threads} | RAM: {ram:.1f} GiB",
        "gpu": "GPU: {gpu} | GPU memory: {memory:.1f} GiB ({memory_type})",
        "local_notice": "Local data stays in ./data; nothing is uploaded automatically.",
        "extended_title": "EXPANDED RESEARCH LABORATORY",
        "extended_quick": "1  Quick diagnostics — short system checks",
        "extended_standard": "2  Standard research suite — full available CPU/AI/GPU/LLM/RAG/Vision/NPU suite",
        "extended_llm": "3  LLM inference — model, contexts and CPU/GPU mode",
        "extended_finetune": "4  Fine-tuning mini benchmark — LoRA / QLoRA (confirmation required)",
        "extended_rag": "5  RAG benchmark — embeddings + vector retrieval + end-to-end RAG",
        "extended_vision": "6  Vision + accelerators — models / ONNX / NPU",
        "extended_custom": "7  Custom test suite",
        "extended_export": "8  Export CSV / JSON / MD + refresh charts and VIAISCORE",
        "back": "0  Back",
        "choice": "Selection: ",
        "matrix_title": "FULL TEST CATALOGUE — LATEST KNOWN RESULT FOR THIS HARDWARE PROFILE",
        "col_test": "TEST",
        "col_status": "STATUS",
        "col_result": "RESULT",
        "col_parrots": "VIAI PARROTS",
        "col_time": "TIME",
        "status_pass": "PASS — test completed",
        "status_fail": "FAIL — execution error",
        "status_skip": "SKIP — attempted, but backend/conditions unavailable",
        "status_notrun": "— — not run",
        "parrots_explain": "VIAI parrots: [100] = reference baseline; [200] = 2x throughput (or 2x lower latency). N/C = measured but not calibrated for the composite score; — = no successful measurement.",
        "run_title": "VIAI  |  VIAISCORE",
        "run_profile": "Current run profile: {profile}",
        "run_details": "CURRENT RUN DETAILS",
        "result_label": "RESULT",
        "time_label": "TIME",
        "measured_label": "MEASURED",
        "not_in_score": "not included in VIAISCORE",
        "group_scores": "GROUP SCORES — VIAI PARROTS",
        "overall_title": "OVERALL PERFORMANCE INDEX",
        "overall_result": "OVERALL RESULT IN VIAI PARROTS",
        "score_label": "VIAISCORE",
        "insufficient": "VIAISCORE: insufficient successful measurements",
        "coverage": "Profile: {profile} | Scoreable-set coverage: {coverage:.1f}% | Tests in index: {count}",
        "index_note": "The index combines latest successful results for this local hardware profile.",
        "missing_note": "Skipped tests are not treated as zero. Compare only matching versions and canonical model lanes.",
        "catalogue_title": "TEST CATALOGUE",
        "catalogue_purpose": "PURPOSE",
        "api_not_configured": "VIAI upload is not configured. Set VIAI_UPLOAD_PUBLIC_KEY in the local .env file.",
        "api_confirm": "Send this anonymized encrypted result to the configured VIAI server? [y/N]: ",
        "api_cancelled": "Upload cancelled. The archive remains stored locally.",
        "archive_created": "Anonymized submission archive created: {path}",
        "api_upload_success": "Upload accepted by VIAI server. Submission ID: {id}",
        "api_upload_failed": "Upload failed: {message}",
        "no_results": "No results available. Run a benchmark first.",
        "history_title": "RUN HISTORY",
        "finished": "Exit.",
        "large_model_choice": "Select model number [0=Back]: ",
        "other_model_tag": "Other Ollama model tag (e.g. llama3.1:8b): ",
        "gpu_missing_skip": "GPU was not detected; AI GPU is skipped rather than running this workload on CPU.",
        "gpu_none": "not detected by available tools",
        "context_range_error": "Each context size must be between 512 and 262144 tokens.",
        "context_count_error": "Specify 1 to 8 distinct context sizes.",
        "coverage_short": "coverage",
        "tests_short": "tests",
        "history_columns": "DATE UTC                         PROFILE              SCORE        Normalizer        Coverage   Run ID",
    },
    "ru": {
        "app_title": "VIAI",
        "description": "Универсальный AI-бенчмарк: CPU / AI CPU / GPU / AI GPU / RAM / Storage / LLM / RAG / Vision / NPU",
        "main_menu": "ГЛАВНОЕ МЕНЮ",
        "menu_quick": "Enter  Быстрый средний тест + общий VIAISCORE (рекомендуется)",
        "menu_extended": "2      Расширенная исследовательская лаборатория — полный набор тестов",
        "menu_large": "3      Большие модели / длительная генерация / загрузка выбранной модели",
        "menu_stress": "4      Стресс-тест (60 секунд; осознанный запуск)",
        "menu_matrix": "5      Показать полную таблицу тестов и последние результаты",
        "menu_history": "6      История запусков",
        "menu_submit": "7      Создать обезличенный ZIP; при подтверждении отправить его в VIAI API по шифрованному HTTPS",
        "menu_exit": "0      Выход",
        "menu_prompt": "Выбор [Enter=Quick + VIAISCORE]: ",
        "local_profile": "Локальный профиль оборудования",
        "os_arch": "ОС: {os} | Архитектура: {arch} | Потоки CPU: {threads} | RAM: {ram:.1f} GiB",
        "gpu": "GPU: {gpu} | Память GPU: {memory:.1f} GiB ({memory_type})",
        "local_notice": "Локальные данные остаются в ./data; автоматически ничего не отправляется.",
        "extended_title": "РАСШИРЕННАЯ ИССЛЕДОВАТЕЛЬСКАЯ ЛАБОРАТОРИЯ",
        "extended_quick": "1  Quick diagnostics — короткая диагностика системы",
        "extended_standard": "2  Standard research suite — полный доступный набор CPU/AI/GPU/LLM/RAG/Vision/NPU",
        "extended_llm": "3  LLM inference — выбор модели, контекстов и режима CPU/GPU",
        "extended_finetune": "4  Fine-tuning mini benchmark — LoRA / QLoRA (требуется подтверждение)",
        "extended_rag": "5  RAG benchmark — embeddings + vector retrieval + полный RAG",
        "extended_vision": "6  Vision + accelerators — модели / ONNX / NPU",
        "extended_custom": "7  Пользовательский набор тестов",
        "extended_export": "8  Экспорт CSV / JSON / MD + обновление графиков и VIAISCORE",
        "back": "0  Назад",
        "choice": "Выбор: ",
        "matrix_title": "ПОЛНЫЙ КАТАЛОГ ТЕСТОВ — ПОСЛЕДНИЙ РЕЗУЛЬТАТ ЭТОГО ПРОФИЛЯ ОБОРУДОВАНИЯ",
        "col_test": "ТЕСТ",
        "col_status": "СТАТУС",
        "col_result": "РЕЗУЛЬТАТ",
        "col_parrots": "VIAI-ПОПУГАИ",
        "col_time": "ВРЕМЯ",
        "status_pass": "PASS — тест выполнен",
        "status_fail": "FAIL — ошибка выполнения",
        "status_skip": "SKIP — тест запускался, но backend/условия недоступны",
        "status_notrun": "— — не запускался",
        "parrots_explain": "VIAI-попугаи: [100] = базовый уровень; [200] = вдвое выше throughput (или вдвое ниже latency). N/C = измерено, но не откалибровано для общего индекса; — = нет успешного измерения.",
        "run_title": "VIAI  |  VIAISCORE",
        "run_profile": "Профиль текущего запуска: {profile}",
        "run_details": "ДЕТАЛИ ТЕКУЩЕГО ЗАПУСКА",
        "result_label": "РЕЗУЛЬТАТ",
        "time_label": "ВРЕМЯ",
        "measured_label": "ИЗМЕРЕНО",
        "not_in_score": "не включён в VIAISCORE",
        "group_scores": "ГРУППОВЫЕ ОЦЕНКИ — VIAI-ПОПУГАИ",
        "overall_title": "ОБЩИЙ ИНДЕКС ПРОИЗВОДИТЕЛЬНОСТИ",
        "overall_result": "ОБЩИЙ РЕЗУЛЬТАТ В VIAI-ПОПУГАЯХ",
        "score_label": "VIAISCORE",
        "insufficient": "VIAISCORE: недостаточно успешных измерений",
        "coverage": "Профиль: {profile} | Покрытие набора для оценки: {coverage:.1f}% | Тестов в индексе: {count}",
        "index_note": "Индекс объединяет последние успешные результаты этого локального профиля оборудования.",
        "missing_note": "Пропуски не считаются нулём. Сравнение корректно при одинаковых версиях и канонических моделях.",
        "catalogue_title": "КАТАЛОГ ТЕСТОВ",
        "catalogue_purpose": "НАЗНАЧЕНИЕ",
        "api_not_configured": "VIAI: не задан публичный ключ загрузки. Укажите VIAI_UPLOAD_PUBLIC_KEY в локальном .env.",
        "api_confirm": "Отправить этот обезличенный зашифрованный результат на сервер VIAI? [y/N]: ",
        "api_cancelled": "Отправка отменена. Архив сохранён локально.",
        "archive_created": "Обезличенный архив подготовлен: {path}",
        "api_upload_success": "Сервер VIAI принял результат. ID отправки: {id}",
        "api_upload_failed": "Ошибка отправки: {message}",
        "no_results": "Нет результатов. Сначала выполните тестирование.",
        "history_title": "ИСТОРИЯ ЗАПУСКОВ",
        "finished": "Завершение.",
        "large_model_choice": "Выбор номера модели [0=Назад]: ",
        "other_model_tag": "Другой тег модели Ollama (например, llama3.1:8b): ",
        "gpu_missing_skip": "GPU не обнаружен; AI GPU пропущен, чтобы не подменять GPU-тест вычислениями CPU.",
        "gpu_none": "не обнаружен доступными средствами",
        "context_range_error": "Размер каждого контекста должен быть от 512 до 262144 токенов.",
        "context_count_error": "Укажите от 1 до 8 разных размеров контекста.",
        "coverage_short": "покрытие",
        "tests_short": "тестов",
        "history_columns": "ДАТА UTC                        ПРОФИЛЬ              ОЦЕНКА       Normalizer        Coverage   Run ID",
    },
    "de": {
        "app_title": "VIAI", "description": "Universeller KI-Hardware-Benchmark: CPU / AI CPU / GPU / AI GPU / RAM / Speicher / LLM / RAG / Vision / NPU",
        "main_menu": "HAUPTMENÜ", "menu_quick": "Enter  Schneller mittlerer Test + VIAISCORE (empfohlen)", "menu_extended": "2      Erweitertes Forschungs-Labor — vollständige Testsuite", "menu_large": "3      Große Modelle / lange Generierung / Modell herunterladen", "menu_stress": "4      Stresstest (60 Sekunden; bewusster Start)", "menu_matrix": "5      Vollständige Testmatrix und letzte Ergebnisse anzeigen", "menu_history": "6      Laufhistorie", "menu_submit": "7      Anonymisiertes ZIP erstellen und optional verschlüsselt per HTTPS POST senden", "menu_exit": "0      Beenden", "menu_prompt": "Auswahl [Enter=Quick + VIAISCORE]: ", "local_profile": "Lokales Hardwareprofil", "os_arch": "OS: {os} | Architektur: {arch} | CPU-Threads: {threads} | RAM: {ram:.1f} GiB", "gpu": "GPU: {gpu} | GPU-Speicher: {memory:.1f} GiB ({memory_type})", "local_notice": "Lokale Daten bleiben in ./data; es wird nichts automatisch hochgeladen.",
        "extended_title": "ERWEITERTES FORSCHUNGS-LABOR", "extended_quick": "1  Kurze Systemdiagnose", "extended_standard": "2  Standard-Forschungssuite — alle verfügbaren CPU/AI/GPU/LLM/RAG/Vision/NPU-Tests", "extended_llm": "3  LLM-Inferenz — Modell, Kontext und CPU/GPU-Modus", "extended_finetune": "4  Fine-Tuning Mini-Benchmark — LoRA / QLoRA (Bestätigung erforderlich)", "extended_rag": "5  RAG-Benchmark — Embeddings + Vektorsuche + RAG-End-to-End", "extended_vision": "6  Vision + Beschleuniger — Modelle / ONNX / NPU", "extended_custom": "7  Benutzerdefinierte Testsuite", "extended_export": "8  CSV / JSON / MD exportieren + Diagramme aktualisieren", "back": "0  Zurück", "choice": "Auswahl: ",
        "matrix_title": "VOLLSTÄNDIGER TESTKATALOG — LETZTES ERGEBNIS DIESES HARDWAREPROFILS", "col_test": "TEST", "col_status": "STATUS", "col_result": "ERGEBNIS", "col_parrots": "VIAI-PAPAGEIEN", "col_time": "ZEIT", "status_pass": "PASS — Test abgeschlossen", "status_fail": "FAIL — Ausführungsfehler", "status_skip": "SKIP — Backend/Bedingungen nicht verfügbar", "status_notrun": "— — nicht ausgeführt", "parrots_explain": "VIAI-Papageien: [100] = Referenzniveau; [200] = doppelte Leistung oder halbierte Latenz. N/C = gemessen, aber nicht kalibriert.",
        "run_title": "VIAI  |  VIAISCORE", "run_profile": "Aktuelles Profil: {profile}", "run_details": "DETAILS DES AKTUELLEN LAUFS", "result_label": "ERGEBNIS", "time_label": "ZEIT", "measured_label": "GEMESSEN", "not_in_score": "nicht in VIAISCORE enthalten", "group_scores": "GRUPPENWERTE — VIAI-PAPAGEIEN", "overall_title": "GESAMTLEISTUNGSINDEX", "overall_result": "GESAMTERGEBNIS IN VIAI-PAPAGEIEN", "score_label": "VIAISCORE", "insufficient": "VIAISCORE: nicht genügend erfolgreiche Messungen", "coverage": "Profil: {profile} | Abdeckung: {coverage:.1f}% | Tests im Index: {count}", "index_note": "Der Index kombiniert die neuesten erfolgreichen Ergebnisse dieses lokalen Hardwareprofils.", "missing_note": "Übersprungene Tests zählen nicht als null.", "catalogue_title": "TESTKATALOG", "catalogue_purpose": "ZWECK", "api_not_configured": "VIAI-Upload nicht konfiguriert. VIAI_UPLOAD_PUBLIC_KEY in der lokalen .env-Datei setzen.", "api_confirm": "Dieses anonymisierte verschlüsselte Ergebnis an VIAI senden? [y/N]: ", "api_cancelled": "Upload abgebrochen. Archiv bleibt lokal gespeichert.", "archive_created": "Anonymisiertes Archiv erstellt: {path}", "api_upload_success": "VIAI-Server hat Ergebnis angenommen. ID: {id}", "api_upload_failed": "Upload fehlgeschlagen: {message}", "no_results": "Keine Ergebnisse vorhanden. Zuerst Benchmark ausführen.", "history_title": "LAUFHISTORIE", "finished": "Beendet.",
    },
    "fr": {
        "app_title": "VIAI", "description": "Benchmark matériel IA universel : CPU / AI CPU / GPU / AI GPU / RAM / stockage / LLM / RAG / Vision / NPU", "main_menu": "MENU PRINCIPAL", "menu_quick": "Entrée  Test rapide moyen + VIAISCORE (recommandé)", "menu_extended": "2      Laboratoire de recherche étendu — suite complète", "menu_large": "3      Grands modèles / génération longue / télécharger un modèle", "menu_stress": "4      Test de stress (60 secondes ; lancement volontaire)", "menu_matrix": "5      Afficher toute la matrice des tests et les derniers résultats", "menu_history": "6      Historique des exécutions", "menu_submit": "7      Créer une archive anonyme et l’envoyer éventuellement chiffrée à l’API VIAI", "menu_exit": "0      Quitter", "menu_prompt": "Choix [Entrée=Quick + VIAISCORE] : ", "local_profile": "Profil matériel local", "os_arch": "OS : {os} | Architecture : {arch} | Threads CPU : {threads} | RAM : {ram:.1f} Gio", "gpu": "GPU : {gpu} | Mémoire GPU : {memory:.1f} Gio ({memory_type})", "local_notice": "Les données restent dans ./data ; aucun envoi automatique.",
        "extended_title": "LABORATOIRE DE RECHERCHE ÉTENDU", "extended_quick": "1  Diagnostics rapides du système", "extended_standard": "2  Suite de recherche standard — tous les tests CPU/IA/GPU/LLM/RAG/Vision/NPU disponibles", "extended_llm": "3  Inférence LLM — modèle, contextes et mode CPU/GPU", "extended_finetune": "4  Mini-benchmark fine-tuning — LoRA / QLoRA (confirmation requise)", "extended_rag": "5  Benchmark RAG — embeddings + recherche vectorielle + RAG complet", "extended_vision": "6  Vision + accélérateurs — modèles / ONNX / NPU", "extended_custom": "7  Suite de tests personnalisée", "extended_export": "8  Export CSV / JSON / MD + actualiser les graphiques", "back": "0  Retour", "choice": "Choix : ",
        "matrix_title": "CATALOGUE COMPLET — DERNIER RÉSULTAT DE CE PROFIL MATÉRIEL", "col_test": "TEST", "col_status": "STATUT", "col_result": "RÉSULTAT", "col_parrots": "PERROQUETS VIAI", "col_time": "DURÉE", "status_pass": "PASS — test terminé", "status_fail": "FAIL — erreur d’exécution", "status_skip": "SKIP — backend/conditions indisponibles", "status_notrun": "— — non exécuté", "parrots_explain": "Perroquets VIAI : [100] = référence ; [200] = débit doublé ou latence divisée par deux. N/C = mesuré, non calibré.",
        "run_title": "VIAI  |  VIAISCORE", "run_profile": "Profil de l’exécution : {profile}", "run_details": "DÉTAILS DE L’EXÉCUTION", "result_label": "RÉSULTAT", "time_label": "DURÉE", "measured_label": "MESURÉ", "not_in_score": "exclu du VIAISCORE", "group_scores": "SCORES PAR GROUPE — PERROQUETS VIAI", "overall_title": "INDICE GLOBAL DE PERFORMANCE", "overall_result": "RÉSULTAT GLOBAL EN PERROQUETS VIAI", "score_label": "VIAISCORE", "insufficient": "VIAISCORE : mesures réussies insuffisantes", "coverage": "Profil : {profile} | Couverture : {coverage:.1f}% | Tests notés : {count}", "index_note": "L’indice combine les derniers résultats réussis de ce profil matériel local.", "missing_note": "Les tests ignorés ne valent pas zéro.", "catalogue_title": "CATALOGUE DES TESTS", "catalogue_purpose": "OBJECTIF", "api_not_configured": "Envoi VIAI non configuré. Définissez VIAI_UPLOAD_PUBLIC_KEY dans le fichier .env local.", "api_confirm": "Envoyer ce résultat anonyme chiffré au serveur VIAI ? [y/N] : ", "api_cancelled": "Envoi annulé. Archive conservée localement.", "archive_created": "Archive anonymisée créée : {path}", "api_upload_success": "Résultat accepté par VIAI. ID : {id}", "api_upload_failed": "Échec de l’envoi : {message}", "no_results": "Aucun résultat. Lancez d’abord un benchmark.", "history_title": "HISTORIQUE DES EXÉCUTIONS", "finished": "Terminé.",
    },
    "es": {
        "app_title": "VIAI", "description": "Benchmark universal de hardware IA: CPU / AI CPU / GPU / AI GPU / RAM / almacenamiento / LLM / RAG / Vision / NPU", "main_menu": "MENÚ PRINCIPAL", "menu_quick": "Enter  Prueba rápida-media + VIAISCORE (recomendado)", "menu_extended": "2      Laboratorio de investigación ampliado — suite completa", "menu_large": "3      Modelos grandes / generación larga / descargar modelo", "menu_stress": "4      Prueba de estrés (60 segundos; inicio consciente)", "menu_matrix": "5      Mostrar matriz completa y últimos resultados", "menu_history": "6      Historial de ejecuciones", "menu_submit": "7      Crear archivo anónimo y enviarlo opcionalmente cifrado a la API VIAI", "menu_exit": "0      Salir", "menu_prompt": "Selección [Enter=Quick + VIAISCORE]: ", "local_profile": "Perfil de hardware local", "os_arch": "SO: {os} | Arquitectura: {arch} | Hilos CPU: {threads} | RAM: {ram:.1f} GiB", "gpu": "GPU: {gpu} | Memoria GPU: {memory:.1f} GiB ({memory_type})", "local_notice": "Los datos locales permanecen en ./data; no se envía nada automáticamente.",
        "extended_title": "LABORATORIO DE INVESTIGACIÓN AMPLIADO", "extended_quick": "1  Diagnóstico rápido del sistema", "extended_standard": "2  Suite estándar — todos los tests CPU/AI/GPU/LLM/RAG/Vision/NPU disponibles", "extended_llm": "3  Inferencia LLM — modelo, contextos y modo CPU/GPU", "extended_finetune": "4  Mini benchmark de fine-tuning — LoRA / QLoRA (requiere confirmación)", "extended_rag": "5  Benchmark RAG — embeddings + búsqueda vectorial + RAG completo", "extended_vision": "6  Vision + aceleradores — modelos / ONNX / NPU", "extended_custom": "7  Suite de pruebas personalizada", "extended_export": "8  Exportar CSV / JSON / MD + actualizar gráficos", "back": "0  Atrás", "choice": "Selección: ",
        "matrix_title": "CATÁLOGO COMPLETO — ÚLTIMO RESULTADO DE ESTE PERFIL DE HARDWARE", "col_test": "PRUEBA", "col_status": "ESTADO", "col_result": "RESULTADO", "col_parrots": "LOROS VIAI", "col_time": "TIEMPO", "status_pass": "PASS — prueba completada", "status_fail": "FAIL — error de ejecución", "status_skip": "SKIP — backend/condiciones no disponibles", "status_notrun": "— — no ejecutada", "parrots_explain": "Loros VIAI: [100] = referencia; [200] = doble rendimiento o mitad de latencia. N/C = medido, no calibrado.",
        "run_title": "VIAI  |  VIAISCORE", "run_profile": "Perfil de ejecución: {profile}", "run_details": "DETALLES DE LA EJECUCIÓN", "result_label": "RESULTADO", "time_label": "TIEMPO", "measured_label": "MEDIDO", "not_in_score": "no incluido en VIAISCORE", "group_scores": "PUNTUACIONES POR GRUPO — LOROS VIAI", "overall_title": "ÍNDICE GLOBAL DE RENDIMIENTO", "overall_result": "RESULTADO GLOBAL EN LOROS VIAI", "score_label": "VIAISCORE", "insufficient": "VIAISCORE: mediciones exitosas insuficientes", "coverage": "Perfil: {profile} | Cobertura: {coverage:.1f}% | Pruebas en índice: {count}", "index_note": "El índice combina los últimos resultados exitosos de este perfil local.", "missing_note": "Las pruebas omitidas no cuentan como cero.", "catalogue_title": "CATÁLOGO DE PRUEBAS", "catalogue_purpose": "PROPÓSITO", "api_not_configured": "Envío VIAI no configurado. Define VIAI_UPLOAD_PUBLIC_KEY en el archivo .env local.", "api_confirm": "¿Enviar este resultado anónimo cifrado al servidor VIAI? [y/N]: ", "api_cancelled": "Envío cancelado. El archivo queda guardado localmente.", "archive_created": "Archivo anonimizado creado: {path}", "api_upload_success": "Servidor VIAI aceptó el resultado. ID: {id}", "api_upload_failed": "Error de envío: {message}", "no_results": "No hay resultados. Ejecuta primero una prueba.", "history_title": "HISTORIAL DE EJECUCIONES", "finished": "Finalizado.",
    },
    "pt": {
        "app_title": "VIAI", "description": "Benchmark universal de hardware IA: CPU / AI CPU / GPU / AI GPU / RAM / armazenamento / LLM / RAG / Vision / NPU", "main_menu": "MENU PRINCIPAL", "menu_quick": "Enter  Teste rápido-médio + VIAISCORE (recomendado)", "menu_extended": "2      Laboratório de pesquisa ampliado — suite completa", "menu_large": "3      Modelos grandes / geração longa / baixar modelo", "menu_stress": "4      Teste de estresse (60 segundos; início consciente)", "menu_matrix": "5      Mostrar matriz completa de testes e últimos resultados", "menu_history": "6      Histórico de execuções", "menu_submit": "7      Criar arquivo anônimo e enviá-lo opcionalmente criptografado à API VIAI", "menu_exit": "0      Sair", "menu_prompt": "Escolha [Enter=Quick + VIAISCORE]: ", "local_profile": "Perfil de hardware local", "os_arch": "SO: {os} | Arquitetura: {arch} | Threads CPU: {threads} | RAM: {ram:.1f} GiB", "gpu": "GPU: {gpu} | Memória GPU: {memory:.1f} GiB ({memory_type})", "local_notice": "Os dados permanecem em ./data; nada é enviado automaticamente.",
        "extended_title": "LABORATÓRIO DE PESQUISA AMPLIADO", "extended_quick": "1  Diagnóstico rápido do sistema", "extended_standard": "2  Suite padrão — todos os testes CPU/AI/GPU/LLM/RAG/Vision/NPU disponíveis", "extended_llm": "3  Inferência LLM — modelo, contextos e modo CPU/GPU", "extended_finetune": "4  Mini benchmark fine-tuning — LoRA / QLoRA (confirmação necessária)", "extended_rag": "5  Benchmark RAG — embeddings + busca vetorial + RAG completo", "extended_vision": "6  Vision + aceleradores — modelos / ONNX / NPU", "extended_custom": "7  Suite de testes personalizada", "extended_export": "8  Exportar CSV / JSON / MD + atualizar gráficos", "back": "0  Voltar", "choice": "Escolha: ",
        "matrix_title": "CATÁLOGO COMPLETO — ÚLTIMO RESULTADO DESTE PERFIL DE HARDWARE", "col_test": "TESTE", "col_status": "STATUS", "col_result": "RESULTADO", "col_parrots": "PAPAGAIOS VIAI", "col_time": "TEMPO", "status_pass": "PASS — teste concluído", "status_fail": "FAIL — erro de execução", "status_skip": "SKIP — backend/condições indisponíveis", "status_notrun": "— — não executado", "parrots_explain": "Papagaios VIAI: [100] = referência; [200] = dobro do desempenho ou metade da latência. N/C = medido, não calibrado.",
        "run_title": "VIAI  |  VIAISCORE", "run_profile": "Perfil atual: {profile}", "run_details": "DETALHES DA EXECUÇÃO ATUAL", "result_label": "RESULTADO", "time_label": "TEMPO", "measured_label": "MEDIDO", "not_in_score": "não incluído no VIAISCORE", "group_scores": "PONTUAÇÕES POR GRUPO — PAPAGAIOS VIAI", "overall_title": "ÍNDICE GERAL DE DESEMPENHO", "overall_result": "RESULTADO GERAL EM PAPAGAIOS VIAI", "score_label": "VIAISCORE", "insufficient": "VIAISCORE: medições bem-sucedidas insuficientes", "coverage": "Perfil: {profile} | Cobertura: {coverage:.1f}% | Testes no índice: {count}", "index_note": "O índice combina os resultados bem-sucedidos mais recentes deste perfil local.", "missing_note": "Testes ignorados não contam como zero.", "catalogue_title": "CATÁLOGO DE TESTES", "catalogue_purpose": "OBJETIVO", "api_not_configured": "Envio VIAI não configurado. Defina VIAI_UPLOAD_PUBLIC_KEY no arquivo .env local.", "api_confirm": "Enviar este resultado anônimo criptografado ao servidor VIAI? [y/N]: ", "api_cancelled": "Envio cancelado. O arquivo permanece local.", "archive_created": "Arquivo anonimizado criado: {path}", "api_upload_success": "Resultado aceito pelo servidor VIAI. ID: {id}", "api_upload_failed": "Falha no envio: {message}", "no_results": "Sem resultados. Execute um teste primeiro.", "history_title": "HISTÓRICO DE EXECUÇÕES", "finished": "Concluído.",
    },
    "it": {
        "app_title": "VIAI", "description": "Benchmark universale hardware IA: CPU / AI CPU / GPU / AI GPU / RAM / storage / LLM / RAG / Vision / NPU", "main_menu": "MENU PRINCIPALE", "menu_quick": "Invio  Test rapido-medio + VIAISCORE (consigliato)", "menu_extended": "2      Laboratorio di ricerca esteso — suite completa", "menu_large": "3      Modelli grandi / generazione lunga / scarica modello", "menu_stress": "4      Stress test (60 secondi; avvio consapevole)", "menu_matrix": "5      Mostra matrice completa e ultimi risultati", "menu_history": "6      Cronologia esecuzioni", "menu_submit": "7      Crea archivio anonimo e invialo eventualmente cifrato all’API VIAI", "menu_exit": "0      Esci", "menu_prompt": "Scelta [Invio=Quick + VIAISCORE]: ", "local_profile": "Profilo hardware locale", "os_arch": "SO: {os} | Architettura: {arch} | Thread CPU: {threads} | RAM: {ram:.1f} GiB", "gpu": "GPU: {gpu} | Memoria GPU: {memory:.1f} GiB ({memory_type})", "local_notice": "I dati restano in ./data; nessun invio automatico.",
        "extended_title": "LABORATORIO DI RICERCA ESTESO", "extended_quick": "1  Diagnostica rapida del sistema", "extended_standard": "2  Suite di ricerca standard — tutti i test CPU/AI/GPU/LLM/RAG/Vision/NPU disponibili", "extended_llm": "3  Inferenza LLM — modello, contesti e modalità CPU/GPU", "extended_finetune": "4  Mini benchmark fine-tuning — LoRA / QLoRA (richiede conferma)", "extended_rag": "5  Benchmark RAG — embeddings + ricerca vettoriale + RAG completo", "extended_vision": "6  Vision + acceleratori — modelli / ONNX / NPU", "extended_custom": "7  Suite di test personalizzata", "extended_export": "8  Esporta CSV / JSON / MD + aggiorna grafici", "back": "0  Indietro", "choice": "Scelta: ",
        "matrix_title": "CATALOGO COMPLETO — ULTIMO RISULTATO DI QUESTO PROFILO HARDWARE", "col_test": "TEST", "col_status": "STATO", "col_result": "RISULTATO", "col_parrots": "PAPPAGALLI VIAI", "col_time": "TEMPO", "status_pass": "PASS — test completato", "status_fail": "FAIL — errore di esecuzione", "status_skip": "SKIP — backend/condizioni non disponibili", "status_notrun": "— — non eseguito", "parrots_explain": "Pappagalli VIAI: [100] = riferimento; [200] = prestazioni doppie o metà latenza. N/C = misurato, non calibrato.",
        "run_title": "VIAI  |  VIAISCORE", "run_profile": "Profilo esecuzione: {profile}", "run_details": "DETTAGLI DELL’ESECUZIONE", "result_label": "RISULTATO", "time_label": "TEMPO", "measured_label": "MISURATO", "not_in_score": "non incluso in VIAISCORE", "group_scores": "PUNTEGGI PER GRUPPO — PAPPAGALLI VIAI", "overall_title": "INDICE GENERALE DI PRESTAZIONE", "overall_result": "RISULTATO GENERALE IN PAPPAGALLI VIAI", "score_label": "VIAISCORE", "insufficient": "VIAISCORE: misurazioni riuscite insufficienti", "coverage": "Profilo: {profile} | Copertura: {coverage:.1f}% | Test nell’indice: {count}", "index_note": "L’indice combina gli ultimi risultati riusciti di questo profilo locale.", "missing_note": "I test saltati non valgono zero.", "catalogue_title": "CATALOGO TEST", "catalogue_purpose": "SCOPO", "api_not_configured": "Invio VIAI non configurato. Imposta VIAI_UPLOAD_PUBLIC_KEY nel file .env locale.", "api_confirm": "Inviare questo risultato anonimo cifrato al server VIAI? [y/N]: ", "api_cancelled": "Invio annullato. Archivio salvato localmente.", "archive_created": "Archivio anonimizzato creato: {path}", "api_upload_success": "Risultato accettato dal server VIAI. ID: {id}", "api_upload_failed": "Invio non riuscito: {message}", "no_results": "Nessun risultato. Esegui prima un benchmark.", "history_title": "CRONOLOGIA ESECUZIONI", "finished": "Terminato.",
    },
    "zh": {
        "app_title": "VIAI", "description": "通用 AI 硬件基准测试：CPU / AI CPU / GPU / AI GPU / 内存 / 存储 / LLM / RAG / Vision / NPU", "main_menu": "主菜单", "menu_quick": "Enter  快速中等测试 + VIAISCORE（推荐）", "menu_extended": "2      扩展研究实验室 — 完整可用测试集", "menu_large": "3      大模型 / 长文本生成 / 下载所选模型", "menu_stress": "4      压力测试（60 秒；需要确认）", "menu_matrix": "5      显示完整测试矩阵和最近结果", "menu_history": "6      运行历史", "menu_submit": "7      创建匿名归档，并可选择加密后发送到 VIAI API", "menu_exit": "0      退出", "menu_prompt": "选择 [Enter=Quick + VIAISCORE]：", "local_profile": "本地硬件配置", "os_arch": "系统：{os} | 架构：{arch} | CPU 线程：{threads} | 内存：{ram:.1f} GiB", "gpu": "GPU：{gpu} | GPU 内存：{memory:.1f} GiB（{memory_type}）", "local_notice": "本地数据保存在 ./data；不会自动上传。",
        "extended_title": "扩展研究实验室", "extended_quick": "1  快速系统诊断", "extended_standard": "2  标准研究套件 — 所有可用 CPU/AI/GPU/LLM/RAG/Vision/NPU 测试", "extended_llm": "3  LLM 推理 — 模型、上下文和 CPU/GPU 模式", "extended_finetune": "4  微调基准 — LoRA / QLoRA（需要确认）", "extended_rag": "5  RAG 基准 — embeddings + 向量检索 + 完整 RAG", "extended_vision": "6  Vision + 加速器 — 模型 / ONNX / NPU", "extended_custom": "7  自定义测试集", "extended_export": "8  导出 CSV / JSON / MD 并更新图表", "back": "0  返回", "choice": "选择：", "matrix_title": "完整测试目录 — 此硬件配置的最新结果", "col_test": "测试", "col_status": "状态", "col_result": "结果", "col_parrots": "VIAI 鹦鹉分", "col_time": "耗时", "status_pass": "PASS — 测试完成", "status_fail": "FAIL — 执行错误", "status_skip": "SKIP — 后端或条件不可用", "status_notrun": "— — 未运行", "parrots_explain": "VIAI 鹦鹉分：[100] = 基准；[200] = 吞吐量翻倍或延迟减半。N/C = 已测量但未校准。",
        "run_title": "VIAI  |  VIAISCORE", "run_profile": "当前运行配置：{profile}", "run_details": "当前运行详情", "result_label": "结果", "time_label": "耗时", "measured_label": "测量值", "not_in_score": "不计入 VIAISCORE", "group_scores": "分组评分 — VIAI 鹦鹉分", "overall_title": "综合性能指数", "overall_result": "综合 VIAI 鹦鹉分", "score_label": "VIAISCORE", "insufficient": "VIAISCORE：成功测量不足", "coverage": "配置：{profile} | 覆盖率：{coverage:.1f}% | 指数测试数：{count}", "index_note": "指数汇总此本地硬件配置的最新成功结果。", "missing_note": "跳过的测试不按零分计算。", "catalogue_title": "测试目录", "catalogue_purpose": "用途", "api_not_configured": "VIAI 上传未配置。请在本地 .env 文件中设置 VIAI_UPLOAD_PUBLIC_KEY。", "api_confirm": "将此加密匿名结果发送到 VIAI 服务器？[y/N]：", "api_cancelled": "上传已取消。归档保存在本地。", "archive_created": "已创建匿名归档：{path}", "api_upload_success": "VIAI 服务器已接收结果。提交 ID：{id}", "api_upload_failed": "上传失败：{message}", "no_results": "没有结果。请先运行测试。", "history_title": "运行历史", "finished": "已退出。",
    },
    "ja": {
        "app_title": "VIAI", "description": "汎用 AI ハードウェアベンチマーク：CPU / AI CPU / GPU / AI GPU / RAM / Storage / LLM / RAG / Vision / NPU", "main_menu": "メインメニュー", "menu_quick": "Enter  クイック標準テスト + VIAISCORE（推奨）", "menu_extended": "2      拡張リサーチラボ — 利用可能な全テスト", "menu_large": "3      大規模モデル / 長時間生成 / モデルをダウンロード", "menu_stress": "4      ストレステスト（60秒；確認が必要）", "menu_matrix": "5      全テスト一覧と最新結果を表示", "menu_history": "6      実行履歴", "menu_submit": "7      匿名アーカイブを作成し、暗号化してVIAI APIへPOST送信", "menu_exit": "0      終了", "menu_prompt": "選択 [Enter=Quick + VIAISCORE]: ", "local_profile": "ローカルハードウェアプロファイル", "os_arch": "OS: {os} | アーキテクチャ: {arch} | CPUスレッド: {threads} | RAM: {ram:.1f} GiB", "gpu": "GPU: {gpu} | GPUメモリ: {memory:.1f} GiB ({memory_type})", "local_notice": "ローカルデータは ./data に保存され、自動送信されません。",
        "extended_title": "拡張リサーチラボ", "extended_quick": "1  クイックシステム診断", "extended_standard": "2  標準研究スイート — 利用可能なCPU/AI/GPU/LLM/RAG/Vision/NPUテスト", "extended_llm": "3  LLM推論 — モデル、コンテキスト、CPU/GPUモード", "extended_finetune": "4  Fine-tuning mini benchmark — LoRA / QLoRA（確認が必要）", "extended_rag": "5  RAGベンチマーク — embeddings + ベクトル検索 + 完全なRAG", "extended_vision": "6  Vision + アクセラレータ — モデル / ONNX / NPU", "extended_custom": "7  カスタムテストスイート", "extended_export": "8  CSV / JSON / MDを出力しグラフを更新", "back": "0  戻る", "choice": "選択：", "matrix_title": "全テストカタログ — このハードウェアプロファイルの最新結果", "col_test": "テスト", "col_status": "状態", "col_result": "結果", "col_parrots": "VIAIスコア", "col_time": "時間", "status_pass": "PASS — 完了", "status_fail": "FAIL — 実行エラー", "status_skip": "SKIP — バックエンド/条件が利用不可", "status_notrun": "— — 未実行", "parrots_explain": "VIAIスコア：[100] = 基準値；[200] = スループット2倍または遅延半分。N/C = 測定済みだが未校正。",
        "run_title": "VIAI  |  VIAISCORE", "run_profile": "現在のプロファイル：{profile}", "run_details": "今回の実行詳細", "result_label": "結果", "time_label": "時間", "measured_label": "測定値", "not_in_score": "VIAISCOREに含まれません", "group_scores": "グループスコア — VIAIポイント", "overall_title": "総合パフォーマンス指数", "overall_result": "総合VIAIポイント", "score_label": "VIAISCORE", "insufficient": "VIAISCORE：成功した測定が不足しています", "coverage": "プロファイル：{profile} | カバレッジ：{coverage:.1f}% | 指数対象テスト：{count}", "index_note": "このローカルハードウェアプロファイルの最新成功結果を統合します。", "missing_note": "スキップされたテストはゼロとして扱いません。", "catalogue_title": "テストカタログ", "catalogue_purpose": "目的", "api_not_configured": "VIAI_UPLOAD_PUBLIC_KEY をローカルの .env ファイルに設定してください。", "api_confirm": "この匿名暗号化結果をVIAIサーバーに送信しますか？ [y/N]: ", "api_cancelled": "送信をキャンセルしました。アーカイブはローカルに保存されています。", "archive_created": "匿名アーカイブを作成しました：{path}", "api_upload_success": "VIAIサーバーが結果を受け付けました。ID：{id}", "api_upload_failed": "送信失敗：{message}", "no_results": "結果がありません。先にベンチマークを実行してください。", "history_title": "実行履歴", "finished": "終了しました。",
    },
    "ko": {
        "app_title": "VIAI", "description": "범용 AI 하드웨어 벤치마크: CPU / AI CPU / GPU / AI GPU / RAM / Storage / LLM / RAG / Vision / NPU", "main_menu": "메인 메뉴", "menu_quick": "Enter  빠른 중간 테스트 + VIAISCORE (권장)", "menu_extended": "2      확장 연구 실험실 — 사용 가능한 전체 테스트", "menu_large": "3      대형 모델 / 장시간 생성 / 모델 다운로드", "menu_stress": "4      스트레스 테스트 (60초; 확인 필요)", "menu_matrix": "5      전체 테스트 매트릭스 및 최신 결과 표시", "menu_history": "6      실행 기록", "menu_submit": "7      익명 아카이브를 만들고 암호화하여 VIAI API로 POST 전송", "menu_exit": "0      종료", "menu_prompt": "선택 [Enter=Quick + VIAISCORE]: ", "local_profile": "로컬 하드웨어 프로필", "os_arch": "OS: {os} | 아키텍처: {arch} | CPU 스레드: {threads} | RAM: {ram:.1f} GiB", "gpu": "GPU: {gpu} | GPU 메모리: {memory:.1f} GiB ({memory_type})", "local_notice": "로컬 데이터는 ./data에 보관되며 자동 업로드되지 않습니다.",
        "extended_title": "확장 연구 실험실", "extended_quick": "1  빠른 시스템 진단", "extended_standard": "2  표준 연구 제품군 — 사용 가능한 CPU/AI/GPU/LLM/RAG/Vision/NPU 테스트", "extended_llm": "3  LLM 추론 — 모델, 컨텍스트 및 CPU/GPU 모드", "extended_finetune": "4  Fine-tuning mini benchmark — LoRA / QLoRA (확인 필요)", "extended_rag": "5  RAG 벤치마크 — embeddings + 벡터 검색 + 전체 RAG", "extended_vision": "6  Vision + 가속기 — 모델 / ONNX / NPU", "extended_custom": "7  사용자 정의 테스트", "extended_export": "8  CSV / JSON / MD 내보내기 + 차트 갱신", "back": "0  뒤로", "choice": "선택: ", "matrix_title": "전체 테스트 카탈로그 — 이 하드웨어 프로필의 최신 결과", "col_test": "테스트", "col_status": "상태", "col_result": "결과", "col_parrots": "VIAI 점수", "col_time": "시간", "status_pass": "PASS — 완료", "status_fail": "FAIL — 실행 오류", "status_skip": "SKIP — 백엔드/조건 사용 불가", "status_notrun": "— — 실행 안 됨", "parrots_explain": "VIAI 점수: [100] = 기준값; [200] = 처리량 2배 또는 지연 시간 절반. N/C = 측정했지만 보정되지 않음.",
        "run_title": "VIAI  |  VIAISCORE", "run_profile": "현재 프로필: {profile}", "run_details": "현재 실행 세부 정보", "result_label": "결과", "time_label": "시간", "measured_label": "측정값", "not_in_score": "VIAISCORE에 포함되지 않음", "group_scores": "그룹 점수 — VIAI 포인트", "overall_title": "종합 성능 지수", "overall_result": "종합 VIAI 포인트", "score_label": "VIAISCORE", "insufficient": "VIAISCORE: 성공한 측정이 부족합니다", "coverage": "프로필: {profile} | 범위: {coverage:.1f}% | 지수 테스트: {count}", "index_note": "이 로컬 하드웨어 프로필의 최신 성공 결과를 결합합니다.", "missing_note": "건너뛴 테스트는 0점으로 처리하지 않습니다.", "catalogue_title": "테스트 카탈로그", "catalogue_purpose": "목적", "api_not_configured": "로컬 .env 파일에 VIAI_UPLOAD_PUBLIC_KEY를 설정하세요.", "api_confirm": "이 익명 암호화 결과를 VIAI 서버로 보내시겠습니까? [y/N]: ", "api_cancelled": "업로드가 취소되었습니다. 아카이브는 로컬에 저장되었습니다.", "archive_created": "익명 아카이브 생성: {path}", "api_upload_success": "VIAI 서버가 결과를 수락했습니다. ID: {id}", "api_upload_failed": "업로드 실패: {message}", "no_results": "결과가 없습니다. 먼저 벤치마크를 실행하세요.", "history_title": "실행 기록", "finished": "종료되었습니다.",
    },
}

_TEST_NAMES: dict[str, dict[str, str]] = {
    "en": {
        "cpu": "CPU single-core integer throughput", "cpu_multi": "CPU multi-core parallel throughput", "ai_cpu_gemm": "AI CPU FP32 matrix multiply", "ai_cpu_int8": "AI CPU INT8 matrix multiply", "memory": "RAM sequential copy bandwidth", "memory_random": "RAM random access", "storage": "Storage sequential read/write", "storage_random": "Storage random 4K I/O", "gpu": "AI GPU FP32 matrix multiply", "gpu_fp16": "AI GPU FP16 matrix multiply", "gpu_bf16": "AI GPU BF16 matrix multiply", "gpu_memory": "AI GPU device memory bandwidth", "multi_gpu_concurrent": "AI GPU multi-device concurrent load", "ai_cpu": "AI CPU LLM inference", "ai_gpu": "AI GPU LLM inference", "llm": "LLM inference", "large_model": "Large model generation", "long_context": "LLM long-context inference", "concurrency": "Concurrent LLM requests", "embeddings_v2": "Embedding generation", "rag_semantic": "RAG semantic retrieval quality", "rag_pipeline": "End-to-end RAG generation", "vision_pretrained": "Vision MobileNetV3 inference", "vision_resnet50": "Vision ResNet50 inference", "vision_efficientnet_b0": "Vision EfficientNet-B0 inference", "vision_ssdlite320": "Vision SSDLite object detection", "onnx_accel": "ONNX accelerator inference", "npu": "NPU inference", "lora": "LoRA adapter training", "qlora": "QLoRA model fine-tuning", "energy": "Energy consumption", "thermal": "Thermal stability", "stress": "Sustained stress load",
    },
    "ru": {
        "cpu": "CPU — однопоточная целочисленная производительность", "cpu_multi": "CPU — многопоточная производительность", "ai_cpu_gemm": "AI CPU — матричные вычисления FP32", "ai_cpu_int8": "AI CPU — матричные вычисления INT8", "memory": "RAM — последовательная пропускная способность", "memory_random": "RAM — случайный доступ", "storage": "Storage — последовательная запись/чтение", "storage_random": "Storage — случайный ввод-вывод 4K", "gpu": "AI GPU — матричные вычисления FP32", "gpu_fp16": "AI GPU — матричные вычисления FP16", "gpu_bf16": "AI GPU — матричные вычисления BF16", "gpu_memory": "AI GPU — пропускная способность памяти", "multi_gpu_concurrent": "AI GPU — параллельная нагрузка нескольких GPU", "ai_cpu": "AI CPU — LLM-инференс", "ai_gpu": "AI GPU — LLM-инференс", "llm": "LLM — инференс", "large_model": "Генерация большой моделью", "long_context": "LLM — длинный контекст", "concurrency": "Параллельные LLM-запросы", "embeddings_v2": "Генерация embeddings", "rag_semantic": "RAG — качество семантического поиска", "rag_pipeline": "Полный RAG — генерация ответа", "vision_pretrained": "Vision — MobileNetV3", "vision_resnet50": "Vision — ResNet50", "vision_efficientnet_b0": "Vision — EfficientNet-B0", "vision_ssdlite320": "Vision — обнаружение объектов SSDLite", "onnx_accel": "ONNX — ускоритель", "npu": "NPU — инференс", "lora": "Обучение адаптера LoRA", "qlora": "Дообучение модели QLoRA", "energy": "Энергопотребление", "thermal": "Температурная стабильность", "stress": "Длительная стресс-нагрузка",
    },
}


def _system_locale() -> str:
    explicit = os.environ.get("VIAI_LANG", "").strip()
    if explicit:
        explicit = explicit.lower().replace("_", "-").split(".")[0].split("-")[0]
        return {"zho": "zh", "jp": "ja", "kr": "ko", "rus": "ru", "eng": "en", "deu": "de", "fra": "fr", "spa": "es", "por": "pt", "ita": "it", "jpn": "ja", "kor": "ko"}.get(explicit, explicit)
    candidates = [os.environ.get(name, "") for name in ("LC_ALL", "LC_MESSAGES", "LANGUAGE", "LANG")]
    try:
        candidates.append(locale.getlocale()[0] or "")
    except (ValueError, TypeError):
        pass
    # Windows may expose translated locale names (for example Russian_Russia).
    locale_names = {
        "english": "en", "russian": "ru", "german": "de", "french": "fr",
        "spanish": "es", "portuguese": "pt", "italian": "it",
        "chinese": "zh", "japanese": "ja", "korean": "ko",
    }
    for candidate in candidates:
        low = candidate.lower()
        for prefix, code in locale_names.items():
            if low.startswith(prefix):
                return code
    for candidate in candidates:
        if candidate:
            match = re.match(r"([a-zA-Z]{2,3})", candidate)
            if match:
                code = match.group(1).lower()
                if code in {"c", "posix"}:
                    continue
                return {"zh": "zh", "zho": "zh", "jp": "ja", "kr": "ko", "rus": "ru", "eng": "en", "deu": "de", "fra": "fr", "spa": "es", "por": "pt", "ita": "it", "jpn": "ja", "kor": "ko"}.get(code, code)
    return "en"


LANG = _system_locale()
if LANG not in SUPPORTED_LANGUAGES:
    LANG = "en"


def set_language(code: str) -> str:
    global LANG
    normalized = (code or "").lower().replace("_", "-").split("-")[0]
    aliases = {"zh-cn": "zh", "zh-tw": "zh", "jp": "ja", "kr": "ko", "pt-br": "pt"}
    normalized = aliases.get(normalized, normalized)
    if normalized not in SUPPORTED_LANGUAGES:
        raise ValueError(f"Unsupported language: {code}")
    LANG = normalized
    return LANG


def t(key: str, **values: Any) -> str:
    pack = _TRANSLATIONS.get(LANG, _TRANSLATIONS["en"])
    template = pack.get(key, _EXTRA_TRANSLATIONS.get(LANG, {}).get(key, _TRANSLATIONS["en"].get(key, _EXTRA_TRANSLATIONS["en"].get(key, key))))
    return template.format(**values) if values else template


def test_title(test_id: str, fallback: str = "") -> str:
    return _TEST_NAMES.get(LANG, {}).get(test_id) or _TEST_NAMES["en"].get(test_id) or fallback or test_id

_EXTRA_TRANSLATIONS: dict[str, dict[str, str]] = {
    "en": {
        "preparing_backend": "PREPARING LOCAL AI BACKEND",
        "ai_tests_skipped": "AI inference tests will be marked SKIP; hardware tests will continue.",
        "llm_tests_skipped": "LLM tests will be skipped; CPU/RAM/GPU/storage tests will continue.",
        "adaptive_model": "Selected adaptive model {model} based on available RAM/VRAM. It is shown in results but is not mixed with the canonical qwen3:4b score lane.",
        "rag_tests_skipped": "Embeddings/RAG tests will be marked SKIP; other tests will continue.",
        "running_profile": "RUNNING PROFILE: {profile} | TESTS: {count} | Ctrl+C interrupts the current test",
        "reports_unavailable": "No VIAISCORE results yet. Run a benchmark first.",
        "reports_updated": "REPORTS UPDATED",
        "score_line": "VIAISCORE = {score:.2f} VIAI parrots",
        "score_unavailable": "VIAISCORE is not available",
        "coverage_line": "Coverage: {coverage:.1f}% | Scoreable tests: {count}",
        "charts_updated": "SVG charts updated. JSON/CSV/MD contain local hardware profile results.",
        "history_empty": "No run history yet.",
        "llm_menu_title": "LLM INFERENCE — CONFIGURE TEST SUITE",
        "model_auto_help": "Model: Enter = automatic selection based on available RAM/VRAM; or enter an installed model / Ollama tag, e.g. qwen3:8b.",
        "ollama_unavailable": "Local Ollama backend is unavailable; LLM test configuration cancelled.",
        "installed_models": "Installed models: ",
        "no_installed_models": "No installed models found; VIAI can download the automatically selected model.",
        "model_prompt": "Model [Enter=auto]: ",
        "model_missing": "Model {model} is not installed; download may use significant disk space.",
        "download_confirm": "Allow this model download? Type DOWNLOAD: ",
        "download_cancelled": "Download selection cancelled.",
        "context_prompt": "Context sizes separated by commas [Enter=1k,4k,8k; example: 1k,4k,16k]: ",
        "context_invalid": "Invalid context list: {error}. Using 1k, 4k, 8k.",
        "mode_desc": "Modes: 1 = CPU only; 2 = GPU only; 3 = compare CPU + GPU.",
        "mode_prompt": "Mode [Enter=3, compare]: ",
        "mode_invalid": "Unknown mode; CPU + GPU comparison will be used.",
        "parameters": "Parameters: contexts={contexts} | mode={mode}",
        "finetune_confirm": "LoRA/QLoRA loads CPU/GPU and may download Qwen3-0.6B from Hugging Face. Type RUN: ",
        "finetune_cancelled": "Fine-tuning cancelled.",
        "available_tests": "Available test IDs:",
        "custom_prompt": "Enter comma-separated test IDs; Enter = full standard suite: ",
        "unknown_tests": "Unknown test IDs: ",
        "qlora_confirm": "QLoRA may download a 0.6B model and use VRAM. Type RUN: ",
        "qlora_cancelled": "QLoRA cancelled.",
        "stress_confirm": "60-second stress test. Type STRESS: ",
        "stress_cancelled": "Stress test cancelled.",
        "unknown_menu": "Unknown menu item.",
        "large_models_title": "QWEN3 MODELS — INSTALLED MODELS MARKED [LOCAL]",
        "large_models_unavailable": "Cannot open the large-model menu without the local Ollama API.",
        "other_model": "7  Enter another Ollama model tag",
        "model_not_selected": "No model selected.",
        "large_warning": "WARNING: download size and RAM/VRAM requirements depend on quantization and may be very large.",
        "download_selected": "Download {model}? Type DOWNLOAD: ",
        "large_generation": "Starting long generation with {model}. Model output is not stored.",
        "stress_main_confirm": "The 60-second stress test can heat and heavily load the system. Type STRESS: ",
        "submission_archive_note": "The ZIP contains allowlisted hardware classes and numeric metrics only. Host/user names, IP/MAC addresses, serial numbers, paths, prompts, outputs, logs, datasets, credentials and private configs are excluded.",
        "archive_local_note": "The archive is saved locally. Configure the four VIAI_UPLOAD_* environment variables, then run menu item 7 again.",
    },
    "ru": {
        "preparing_backend": "ПОДГОТОВКА ЛОКАЛЬНОГО AI BACKEND",
        "ai_tests_skipped": "AI inference tests будут отмечены SKIP, остальные аппаратные тесты продолжатся.",
        "llm_tests_skipped": "LLM-тесты будут пропущены; CPU/RAM/GPU/storage тесты продолжатся.",
        "adaptive_model": "Выбрана адаптивная модель {model} по запасу RAM/VRAM. Результат виден в таблице, но не смешивается с канонической линией qwen3:4b.",
        "rag_tests_skipped": "Embeddings/RAG тесты будут отмечены SKIP; остальные тесты продолжатся.",
        "running_profile": "ЗАПУСК ПРОФИЛЯ: {profile} | ТЕСТОВ: {count} | Ctrl+C прерывает текущий тест",
        "reports_unavailable": "Нет результатов VIAISCORE. Сначала выполните тест.",
        "reports_updated": "ОТЧЁТЫ ОБНОВЛЕНЫ",
        "score_line": "VIAISCORE = {score:.2f} VIAI-попугаев",
        "score_unavailable": "VIAISCORE пока не рассчитан",
        "coverage_line": "Покрытие: {coverage:.1f}% | Тестов для оценки: {count}",
        "charts_updated": "SVG-графики обновлены. JSON/CSV/MD содержат результаты локального профиля.",
        "history_empty": "История запусков пока пуста.",
        "llm_menu_title": "LLM INFERENCE — НАСТРОЙКА НАБОРА",
        "model_auto_help": "Модель: Enter = автоматический выбор по RAM/VRAM; либо выберите установленную модель или тег Ollama, например qwen3:8b.",
        "ollama_unavailable": "Локальный Ollama backend недоступен; настройка LLM-теста отменена.",
        "installed_models": "Установленные модели: ",
        "no_installed_models": "Установленные модели не найдены; VIAI может скачать автоматически выбранную модель.",
        "model_prompt": "Модель [Enter=авто]: ",
        "model_missing": "Модель {model} не установлена; загрузка может занять много места.",
        "download_confirm": "Разрешить скачивание? Напишите DOWNLOAD: ",
        "download_cancelled": "Выбор загрузки отменён.",
        "context_prompt": "Контексты через запятую [Enter=1k,4k,8k; пример: 1k,4k,16k]: ",
        "context_invalid": "Некорректный список контекстов: {error}. Использую 1k, 4k, 8k.",
        "mode_desc": "Режимы: 1 — только CPU; 2 — только GPU; 3 — сравнить CPU + GPU.",
        "mode_prompt": "Режим [Enter=3, сравнение]: ",
        "mode_invalid": "Неизвестный режим; используется сравнение CPU + GPU.",
        "parameters": "Параметры: contexts={contexts} | mode={mode}",
        "finetune_confirm": "LoRA/QLoRA создаст нагрузку на CPU/GPU и может скачать Qwen3-0.6B из Hugging Face. Напишите RUN: ",
        "finetune_cancelled": "Fine-tuning отменён.",
        "available_tests": "Доступные ID тестов:",
        "custom_prompt": "Введите ID через запятую; Enter = полный стандартный набор: ",
        "unknown_tests": "Неизвестные ID тестов: ",
        "qlora_confirm": "QLoRA может скачать модель 0.6B и занять VRAM. Напишите RUN: ",
        "qlora_cancelled": "QLoRA отменён.",
        "stress_confirm": "Стресс-тест длится 60 секунд. Напишите STRESS: ",
        "stress_cancelled": "Стресс-тест отменён.",
        "unknown_menu": "Неизвестный пункт меню.",
        "large_models_title": "МОДЕЛИ QWEN3 — УСТАНОВЛЕННЫЕ ОТМЕЧЕНЫ [LOCAL]",
        "large_models_unavailable": "Невозможно открыть меню больших моделей без локального Ollama API.",
        "other_model": "7  Ввести другой тег модели Ollama",
        "model_not_selected": "Модель не выбрана.",
        "large_warning": "ВНИМАНИЕ: размер загрузки и RAM/VRAM зависят от квантования и могут быть очень большими.",
        "download_selected": "Начать загрузку {model}? Напишите DOWNLOAD: ",
        "large_generation": "Запускаю длительную генерацию модели {model}. Вывод модели не сохраняется.",
        "stress_main_confirm": "Стресс-тест 60 секунд может нагревать и сильно нагружать систему. Напишите STRESS: ",
        "submission_archive_note": "В ZIP входят только разрешённые классы оборудования и числовые метрики. Host/user, IP/MAC, серийные номера, пути, prompts, outputs, логи, datasets, credentials и private configs исключены.",
        "archive_local_note": "Архив сохранён локально. Настройте четыре переменные VIAI_UPLOAD_*, затем повторите пункт 7.",
    },
}

# Desktop GUI strings. Existing result/status terms are shared with the CLI.
_GUI_TRANSLATIONS: dict[str, dict[str, str]] = {
    "en": {
        "gui_subtitle": "Automatic hardware and AI benchmark laboratory",
        "gui_score": "OVERALL VIAISCORE",
        "gui_coverage": "SCORE COVERAGE",
        "gui_state": "STATUS",
        "gui_run_all": "Run full research suite",
        "gui_quick": "Quick diagnostics",
        "gui_standard": "Standard research suite",
        "gui_llm": "LLM CPU + GPU comparison",
        "gui_finetune": "Fine-tuning (LoRA / QLoRA)",
        "gui_stress": "Stress / thermal / energy",
        "gui_large": "Long generation / large models",
        "gui_matrix": "Full test results",
        "gui_export": "Export reports",
        "gui_upload": "Share VIAI results",
        "gui_upload_title": "Share with VIAI",
        "gui_clear": "Clear output",
        "gui_ready": "Ready",
        "gui_running": "Running: {name}",
        "gui_done": "Completed",
        "gui_busy": "A benchmark is already running.",
        "gui_confirm_heavy": "Run resource-intensive tests now? This includes long generation, LoRA/QLoRA (QLoRA may download a Hugging Face model), energy/thermal measurement and a 60-second stress test. Continue?",
        "gui_confirm_finetune": "Run LoRA and QLoRA? QLoRA requires compatible CUDA/PyTorch/bitsandbytes and can download Qwen3-0.6B from Hugging Face.",
        "gui_confirm_stress": "Run a 60-second sustained-load test? CPU/GPU temperature and power may rise.",
        "gui_confirm_upload": "Help improve VIAI by sharing your benchmark. Only anonymized hardware class and benchmark measurements are included; personal files, paths, prompts, model outputs, logs, network data and secrets are excluded. The archive is encrypted before sending. Share this contribution now?",
        "gui_upload_missing": "VIAI upload needs the server public key. Set VIAI_UPLOAD_PUBLIC_KEY in the local .env file; you can still create an anonymized ZIP locally.",
        "gui_upload_preparing": "Preparing your anonymous VIAI contribution…",
        "gui_upload_sending": "Encrypting the report and sending it securely to VIAI…",
        "gui_upload_success": "Thank you — VIAI received your contribution. Reference: {id}",
        "gui_upload_failed": "The report could not be sent. Your archive remains on this computer. Details: {message}",
        "gui_downloading": "Downloading model…",
        "gui_no_results": "No benchmark results yet. The initial full suite starts automatically.",
        "gui_auto_start": "VIAI starts the complete available Standard Research Suite automatically. Resource-intensive tests require OK/Cancel confirmation.",
        "gui_hw": "Hardware",
        "gui_log": "BENCHMARK OUTPUT",
        "gui_select_model": "Ollama model tag (e.g. qwen3:8b)",
        "gui_large_download": "Continue? VIAI will download this model only if it is missing; the download may be several GB.",
        "gui_cancelled": "Cancelled",
        "gui_exports_done": "Reports exported to: {path}",
    },
    "ru": {
        "gui_subtitle": "Автоматическая лаборатория тестирования оборудования и AI",
        "gui_score": "ОБЩИЙ VIAISCORE",
        "gui_coverage": "ПОКРЫТИЕ ОЦЕНКИ",
        "gui_state": "СОСТОЯНИЕ",
        "gui_run_all": "Запустить полную лабораторию",
        "gui_quick": "Быстрая диагностика",
        "gui_standard": "Полный исследовательский набор",
        "gui_llm": "Сравнение LLM CPU + GPU",
        "gui_finetune": "Fine-tuning (LoRA / QLoRA)",
        "gui_stress": "Стресс / температура / энергия",
        "gui_large": "Длительная генерация / большие модели",
        "gui_matrix": "Полная таблица результатов",
        "gui_export": "Экспорт отчётов",
        "gui_upload": "Поделиться результатами VIAI",
        "gui_upload_title": "Поделиться с VIAI",
        "gui_clear": "Очистить вывод",
        "gui_ready": "Готово",
        "gui_running": "Выполняется: {name}",
        "gui_done": "Завершено",
        "gui_busy": "Бенчмарк уже выполняется.",
        "gui_confirm_heavy": "Запустить ресурсоёмкие тесты? В набор входят длительная генерация, LoRA/QLoRA (QLoRA может скачать модель с Hugging Face), измерение температуры/энергии и 60-секундный стресс-тест. Продолжить?",
        "gui_confirm_finetune": "Запустить LoRA и QLoRA? Для QLoRA нужны совместимые CUDA/PyTorch/bitsandbytes; модель Qwen3-0.6B может быть скачана с Hugging Face.",
        "gui_confirm_stress": "Запустить 60-секундную непрерывную нагрузку? Температура CPU/GPU и энергопотребление могут повыситься.",
        "gui_confirm_upload": "Помогите развитию VIAI — поделитесь результатами бенчмарка. В отчёт входят только обезличенные сведения об оборудовании и измерения производительности. Личные файлы, пути, запросы и ответы моделей, журналы, сетевые данные и секреты не отправляются. Перед отправкой архив шифруется для сервера VIAI. Поделиться результатами сейчас?",
        "gui_upload_missing": "Для отправки VIAI нужен публичный ключ сервера. Укажите VIAI_UPLOAD_PUBLIC_KEY в локальном .env; обезличенный ZIP можно создать и без него.",
        "gui_upload_preparing": "Готовим обезличенный вклад в VIAI…",
        "gui_upload_sending": "Шифруем отчёт и безопасно отправляем его в VIAI…",
        "gui_upload_success": "Спасибо! VIAI получил ваш вклад. Номер отправки: {id}",
        "gui_upload_failed": "Не удалось отправить отчёт. Архив остался на этом компьютере. Подробности: {message}",
        "gui_downloading": "Загружается модель…",
        "gui_no_results": "Результатов пока нет. Полный набор тестов запустится автоматически.",
        "gui_auto_start": "VIAI автоматически запускает полный доступный Standard Research Suite. Ресурсоёмкие тесты требуют подтверждения OK/Cancel.",
        "gui_hw": "Оборудование",
        "gui_log": "ВЫВОД БЕНЧМАРКА",
        "gui_select_model": "Тег модели Ollama (например, qwen3:8b)",
        "gui_large_download": "Продолжить? VIAI скачает модель, только если её ещё нет; загрузка может занимать несколько ГБ.",
        "gui_cancelled": "Отменено",
        "gui_exports_done": "Отчёты сохранены в: {path}",
    },
    "de": {
        "gui_subtitle": "Automatisches Hardware- und KI-Benchmark-Labor", "gui_score": "GESAMT-VIAISCORE", "gui_coverage": "BEWERTUNGSABDECKUNG", "gui_state": "STATUS", "gui_run_all": "Vollständigen Testsatz starten", "gui_quick": "Schnelldiagnose", "gui_standard": "Standard-Forschungstests", "gui_llm": "LLM-CPU- und GPU-Vergleich", "gui_finetune": "Fine-Tuning (LoRA / QLoRA)", "gui_stress": "Stresstest / Temperatur / Energie", "gui_large": "Lange Generierung / große Modelle", "gui_matrix": "Alle Testergebnisse", "gui_export": "Berichte exportieren", "gui_upload": "Verschlüsselte Ergebnisse senden", "gui_clear": "Ausgabe leeren", "gui_ready": "Bereit", "gui_running": "Läuft: {name}", "gui_done": "Abgeschlossen", "gui_busy": "Ein Benchmark läuft bereits.", "gui_confirm_heavy": "Ressourcenintensive Tests starten? Enthalten sind lange Generierung, LoRA/QLoRA, Energie-/Temperaturmessung und ein 60-Sekunden-Stresstest. Fortfahren?", "gui_confirm_finetune": "LoRA und QLoRA starten? QLoRA benötigt kompatible CUDA/PyTorch/bitsandbytes und kann Qwen3-0.6B herunterladen.", "gui_confirm_stress": "60 Sekunden Dauerlast ausführen? CPU-/GPU-Temperatur und Leistungsaufnahme können steigen.", "gui_confirm_upload": "Anonymisiertes, verschlüsseltes Benchmark-Archiv an den VIAI-Server senden?", "gui_upload_missing": "Für den VIAI-Upload wird der öffentliche Serverschlüssel benötigt. VIAI_UPLOAD_PUBLIC_KEY in der lokalen .env-Datei setzen; ein anonymisiertes ZIP kann auch ohne Schlüssel lokal erstellt werden.", "gui_no_results": "Noch keine Ergebnisse. Der vollständige Testsatz startet automatisch.", "gui_auto_start": "VIAI startet automatisch die verfügbare Standard-Forschungssuite. Ressourcenintensive Tests benötigen OK/Abbrechen.", "gui_hw": "Hardware", "gui_log": "BENCHMARK-AUSGABE", "gui_select_model": "Ollama-Modell-Tag (z. B. qwen3:8b)", "gui_large_download": "Fortfahren? VIAI lädt das Modell nur herunter, wenn es fehlt; der Download kann mehrere GB groß sein.", "gui_cancelled": "Abgebrochen", "gui_exports_done": "Berichte exportiert nach: {path}",
    },
    "fr": {
        "gui_subtitle": "Laboratoire automatique de test matériel et IA", "gui_score": "VIAISCORE GLOBAL", "gui_coverage": "COUVERTURE DU SCORE", "gui_state": "ÉTAT", "gui_run_all": "Lancer toute la suite", "gui_quick": "Diagnostic rapide", "gui_standard": "Suite de recherche standard", "gui_llm": "Comparaison LLM CPU + GPU", "gui_finetune": "Fine-tuning (LoRA / QLoRA)", "gui_stress": "Stress / température / énergie", "gui_large": "Génération longue / grands modèles", "gui_matrix": "Tous les résultats", "gui_export": "Exporter les rapports", "gui_upload": "Envoyer les résultats chiffrés", "gui_clear": "Effacer la sortie", "gui_ready": "Prêt", "gui_running": "En cours : {name}", "gui_done": "Terminé", "gui_busy": "Un benchmark est déjà en cours.", "gui_confirm_heavy": "Lancer les tests intensifs ? Génération longue, LoRA/QLoRA, mesures énergétiques/thermiques et test de stress de 60 secondes. Continuer ?", "gui_confirm_finetune": "Lancer LoRA et QLoRA ? QLoRA nécessite CUDA/PyTorch/bitsandbytes compatibles et peut télécharger Qwen3-0.6B.", "gui_confirm_stress": "Lancer une charge continue de 60 secondes ? La température et la consommation peuvent augmenter.", "gui_confirm_upload": "Envoyer l’archive de benchmark anonymisée et chiffrée au serveur VIAI ?", "gui_upload_missing": "VIAI_UPLOAD_PUBLIC_KEY manque. Une archive anonymisée peut être créée localement.", "gui_no_results": "Aucun résultat pour le moment. La suite complète démarre automatiquement.", "gui_auto_start": "VIAI démarre automatiquement la suite de recherche standard. Les tests intensifs nécessitent OK/Annuler.", "gui_hw": "Matériel", "gui_select_model": "Tag du modèle Ollama (ex. qwen3:8b)", "gui_large_download": "Continuer ? VIAI téléchargera le modèle seulement s’il manque ; le téléchargement peut atteindre plusieurs Go.", "gui_cancelled": "Annulé", "gui_exports_done": "Rapports exportés vers : {path}",
    },
    "es": {
        "gui_subtitle": "Laboratorio automático de pruebas de hardware e IA", "gui_score": "VIAISCORE GENERAL", "gui_coverage": "COBERTURA DE PUNTUACIÓN", "gui_state": "ESTADO", "gui_run_all": "Ejecutar suite completa", "gui_quick": "Diagnóstico rápido", "gui_standard": "Suite estándar de investigación", "gui_llm": "Comparación LLM CPU + GPU", "gui_finetune": "Fine-tuning (LoRA / QLoRA)", "gui_stress": "Estrés / temperatura / energía", "gui_large": "Generación larga / modelos grandes", "gui_matrix": "Todos los resultados", "gui_export": "Exportar informes", "gui_upload": "Enviar resultados cifrados", "gui_clear": "Limpiar salida", "gui_ready": "Listo", "gui_running": "En ejecución: {name}", "gui_done": "Completado", "gui_busy": "Ya hay un benchmark en ejecución.", "gui_confirm_heavy": "¿Ejecutar pruebas intensivas? Incluye generación larga, LoRA/QLoRA, medición de energía/temperatura y estrés de 60 segundos. ¿Continuar?", "gui_confirm_finetune": "¿Ejecutar LoRA y QLoRA? QLoRA necesita CUDA/PyTorch/bitsandbytes compatibles y puede descargar Qwen3-0.6B.", "gui_confirm_stress": "¿Ejecutar carga sostenida durante 60 segundos? La temperatura y el consumo pueden aumentar.", "gui_confirm_upload": "¿Enviar el archivo de benchmark anonimizado y cifrado al servidor VIAI?", "gui_upload_missing": "Falta VIAI_UPLOAD_PUBLIC_KEY. Se puede crear un ZIP anonimizado localmente.", "gui_no_results": "Todavía no hay resultados. La suite completa se inicia automáticamente.", "gui_auto_start": "VIAI inicia automáticamente la suite estándar. Las pruebas intensivas requieren OK/Cancelar.", "gui_hw": "Hardware", "gui_select_model": "Etiqueta del modelo Ollama (p. ej., qwen3:8b)", "gui_large_download": "¿Continuar? VIAI descargará el modelo solo si falta; la descarga puede ocupar varios GB.", "gui_cancelled": "Cancelado", "gui_exports_done": "Informes exportados a: {path}",
    },
    "pt": {
        "gui_subtitle": "Laboratório automático de benchmark de hardware e IA", "gui_score": "VIAISCORE GERAL", "gui_coverage": "COBERTURA DA PONTUAÇÃO", "gui_state": "STATUS", "gui_run_all": "Executar suíte completa", "gui_quick": "Diagnóstico rápido", "gui_standard": "Suíte padrão de pesquisa", "gui_llm": "Comparação LLM CPU + GPU", "gui_finetune": "Fine-tuning (LoRA / QLoRA)", "gui_stress": "Estresse / temperatura / energia", "gui_large": "Geração longa / modelos grandes", "gui_matrix": "Todos os resultados", "gui_export": "Exportar relatórios", "gui_upload": "Enviar resultados criptografados", "gui_clear": "Limpar saída", "gui_ready": "Pronto", "gui_running": "Executando: {name}", "gui_done": "Concluído", "gui_busy": "Já existe um benchmark em execução.", "gui_confirm_heavy": "Executar testes pesados? Inclui geração longa, LoRA/QLoRA, medição de energia/temperatura e estresse de 60 segundos. Continuar?", "gui_confirm_finetune": "Executar LoRA e QLoRA? QLoRA exige CUDA/PyTorch/bitsandbytes compatíveis e pode baixar Qwen3-0.6B.", "gui_confirm_stress": "Executar carga contínua por 60 segundos? Temperatura e consumo podem subir.", "gui_confirm_upload": "Enviar o arquivo anonimizado e criptografado ao servidor VIAI?", "gui_upload_missing": "Falta VIAI_UPLOAD_PUBLIC_KEY. Ainda é possível criar um ZIP anonimizado localmente.", "gui_no_results": "Ainda não há resultados. A suíte completa inicia automaticamente.", "gui_auto_start": "VIAI inicia automaticamente a suíte padrão. Testes intensivos exigem OK/Cancelar.", "gui_hw": "Hardware", "gui_select_model": "Tag do modelo Ollama (ex.: qwen3:8b)", "gui_large_download": "Continuar? VIAI baixará o modelo apenas se estiver ausente; o download pode ocupar vários GB.", "gui_cancelled": "Cancelado", "gui_exports_done": "Relatórios exportados para: {path}",
    },
    "it": {
        "gui_subtitle": "Laboratorio automatico di benchmark hardware e IA", "gui_score": "VIAISCORE TOTALE", "gui_coverage": "COPERTURA PUNTEGGIO", "gui_state": "STATO", "gui_run_all": "Esegui suite completa", "gui_quick": "Diagnostica rapida", "gui_standard": "Suite standard di ricerca", "gui_llm": "Confronto LLM CPU + GPU", "gui_finetune": "Fine-tuning (LoRA / QLoRA)", "gui_stress": "Stress / temperatura / energia", "gui_large": "Generazione lunga / modelli grandi", "gui_matrix": "Tutti i risultati", "gui_export": "Esporta report", "gui_upload": "Invia risultati crittografati", "gui_clear": "Cancella output", "gui_ready": "Pronto", "gui_running": "In esecuzione: {name}", "gui_done": "Completato", "gui_busy": "Un benchmark è già in esecuzione.", "gui_confirm_heavy": "Avviare i test intensivi? Include generazione lunga, LoRA/QLoRA, misure energetiche/termiche e stress di 60 secondi. Continuare?", "gui_confirm_finetune": "Eseguire LoRA e QLoRA? QLoRA richiede CUDA/PyTorch/bitsandbytes compatibili e può scaricare Qwen3-0.6B.", "gui_confirm_stress": "Eseguire un carico continuo di 60 secondi? Temperatura e consumo possono aumentare.", "gui_confirm_upload": "Inviare l'archivio benchmark anonimo e crittografato al server VIAI?", "gui_upload_missing": "Manca VIAI_UPLOAD_PUBLIC_KEY. È comunque possibile creare un archivio ZIP anonimo in locale.", "gui_no_results": "Nessun risultato. La suite completa si avvia automaticamente.", "gui_auto_start": "VIAI avvia automaticamente la suite standard. I test intensivi richiedono OK/Annulla.", "gui_hw": "Hardware", "gui_select_model": "Tag modello Ollama (es. qwen3:8b)", "gui_large_download": "Continuare? VIAI scaricherà il modello solo se manca; il download può richiedere diversi GB.", "gui_cancelled": "Annullato", "gui_exports_done": "Report esportati in: {path}",
    },
    "zh": {
        "gui_subtitle": "自动硬件与人工智能基准测试实验室", "gui_score": "总 VIAISCORE", "gui_coverage": "评分覆盖率", "gui_state": "状态", "gui_run_all": "运行完整研究套件", "gui_quick": "快速诊断", "gui_standard": "标准研究测试套件", "gui_llm": "LLM CPU + GPU 对比", "gui_finetune": "微调（LoRA / QLoRA）", "gui_stress": "压力 / 温度 / 能耗", "gui_large": "长文本生成 / 大模型", "gui_matrix": "全部测试结果", "gui_export": "导出报告", "gui_upload": "上传加密结果", "gui_clear": "清空输出", "gui_ready": "就绪", "gui_running": "正在运行：{name}", "gui_done": "已完成", "gui_busy": "已有基准测试正在运行。", "gui_confirm_heavy": "运行高负载测试？包括长文本生成、LoRA/QLoRA、能耗和温度测量以及 60 秒压力测试。继续？", "gui_confirm_finetune": "运行 LoRA 和 QLoRA？QLoRA 需要兼容的 CUDA/PyTorch/bitsandbytes，并可能下载 Qwen3-0.6B。", "gui_confirm_stress": "运行 60 秒持续负载测试？CPU/GPU 温度和功耗可能升高。", "gui_confirm_upload": "将匿名加密的基准测试档案发送到 VIAI 服务器？", "gui_upload_missing": "尚未设置 VIAI_UPLOAD_PUBLIC_KEY。仍可在本地创建匿名 ZIP。", "gui_no_results": "暂无结果。完整测试套件将自动启动。", "gui_auto_start": "VIAI 自动运行完整标准研究套件。高负载测试需要 OK/取消确认。", "gui_hw": "硬件", "gui_select_model": "Ollama 模型标签（例如 qwen3:8b）", "gui_large_download": "继续？仅当模型尚未安装时，VIAI 才会下载；下载可能需要数 GB。", "gui_cancelled": "已取消", "gui_exports_done": "报告已导出到：{path}",
    },
    "ja": {
        "gui_subtitle": "ハードウェアとAIの自動ベンチマークラボ", "gui_score": "総合 VIAISCORE", "gui_coverage": "スコア対象率", "gui_state": "状態", "gui_run_all": "研究テスト一式を実行", "gui_quick": "クイック診断", "gui_standard": "標準研究テスト", "gui_llm": "LLM CPU + GPU 比較", "gui_finetune": "ファインチューニング (LoRA / QLoRA)", "gui_stress": "ストレス / 温度 / 電力", "gui_large": "長時間生成 / 大規模モデル", "gui_matrix": "全テスト結果", "gui_export": "レポートをエクスポート", "gui_upload": "暗号化した結果を送信", "gui_clear": "出力を消去", "gui_ready": "準備完了", "gui_running": "実行中: {name}", "gui_done": "完了", "gui_busy": "ベンチマークは既に実行中です。", "gui_confirm_heavy": "高負荷テストを実行しますか？長時間生成、LoRA/QLoRA、電力・温度測定、60秒ストレステストを含みます。続行しますか？", "gui_confirm_finetune": "LoRA と QLoRA を実行しますか？QLoRA には互換性のある CUDA/PyTorch/bitsandbytes が必要で、Qwen3-0.6B をダウンロードする場合があります。", "gui_confirm_stress": "60秒間の連続負荷テストを実行しますか？CPU/GPU の温度と電力が上昇する可能性があります。", "gui_confirm_upload": "匿名化・暗号化されたベンチマークアーカイブを VIAI サーバーに送信しますか？", "gui_upload_missing": "VIAI_UPLOAD_PUBLIC_KEY が未設定です。匿名 ZIP はローカルに作成できます。", "gui_no_results": "まだ結果はありません。完全なテストスイートを自動開始します。", "gui_auto_start": "VIAI は標準研究テストを自動実行します。高負荷テストには OK/キャンセルの確認が必要です。", "gui_hw": "ハードウェア", "gui_select_model": "Ollama モデルタグ（例: qwen3:8b）", "gui_large_download": "続行しますか？モデルが未インストールの場合のみ VIAI がダウンロードします。数GB必要な場合があります。", "gui_cancelled": "キャンセル", "gui_exports_done": "レポートの保存先: {path}",
    },
    "ko": {
        "gui_subtitle": "자동 하드웨어 및 AI 벤치마크 실험실", "gui_score": "전체 VIAISCORE", "gui_coverage": "점수 범위", "gui_state": "상태", "gui_run_all": "전체 연구 테스트 실행", "gui_quick": "빠른 진단", "gui_standard": "표준 연구 테스트", "gui_llm": "LLM CPU + GPU 비교", "gui_finetune": "파인튜닝 (LoRA / QLoRA)", "gui_stress": "스트레스 / 온도 / 전력", "gui_large": "장시간 생성 / 대형 모델", "gui_matrix": "전체 테스트 결과", "gui_export": "보고서 내보내기", "gui_upload": "암호화 결과 업로드", "gui_clear": "출력 지우기", "gui_ready": "준비", "gui_running": "실행 중: {name}", "gui_done": "완료", "gui_busy": "벤치마크가 이미 실행 중입니다.", "gui_confirm_heavy": "고부하 테스트를 실행할까요? 장시간 생성, LoRA/QLoRA, 전력·온도 측정 및 60초 스트레스 테스트가 포함됩니다. 계속할까요?", "gui_confirm_finetune": "LoRA와 QLoRA를 실행할까요? QLoRA에는 호환 CUDA/PyTorch/bitsandbytes가 필요하며 Qwen3-0.6B를 다운로드할 수 있습니다.", "gui_confirm_stress": "60초 지속 부하 테스트를 실행할까요? CPU/GPU 온도와 전력 사용량이 증가할 수 있습니다.", "gui_confirm_upload": "익명화 및 암호화된 벤치마크 아카이브를 VIAI 서버로 전송할까요?", "gui_upload_missing": "VIAI_UPLOAD_PUBLIC_KEY가 설정되지 않았습니다. 익명 ZIP은 로컬에서 만들 수 있습니다.", "gui_no_results": "아직 결과가 없습니다. 전체 테스트가 자동으로 시작됩니다.", "gui_auto_start": "VIAI가 표준 연구 테스트를 자동으로 시작합니다. 고부하 테스트는 OK/취소 확인이 필요합니다.", "gui_hw": "하드웨어", "gui_select_model": "Ollama 모델 태그 (예: qwen3:8b)", "gui_large_download": "계속할까요? 모델이 없을 때만 VIAI가 다운로드합니다. 몇 GB가 필요할 수 있습니다.", "gui_cancelled": "취소됨", "gui_exports_done": "보고서 저장 위치: {path}",
    },
}
for _language, _values in _GUI_TRANSLATIONS.items():
    _EXTRA_TRANSLATIONS.setdefault(_language, {}).update(_values)
