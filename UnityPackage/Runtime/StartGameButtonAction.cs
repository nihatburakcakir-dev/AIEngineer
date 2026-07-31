using System;
using System.Linq;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.SceneManagement;

namespace AIEngineer.Runtime
{
    /// <summary>Runtime action attached to generated start buttons.</summary>
    public sealed class StartGameButtonAction : MonoBehaviour, IPointerClickHandler
    {
        public GameObject entranceRoot;
        public GameObject gameplayRoot;
        public string gameplayScenePath;
        public string legacyStartButtonPath = "Canvas/MenuPanel/Start";
        public GeneratedMenuIsolation menuIsolation;

        public void OnPointerClick(PointerEventData eventData) => BeginGame();

        public void BeginGame()
        {
            if (menuIsolation != null) menuIsolation.Release();
            var currentScenePath = SceneManager.GetActiveScene().path.Replace('\\', '/');
            var requestedScenePath = (gameplayScenePath ?? string.Empty).Replace('\\', '/');
            if (!string.IsNullOrWhiteSpace(requestedScenePath) && !string.Equals(currentScenePath, requestedScenePath, System.StringComparison.OrdinalIgnoreCase))
            {
                var loadedScene = SceneManager.GetSceneByPath(requestedScenePath);
                if (loadedScene.IsValid() && loadedScene.isLoaded)
                {
                    SceneManager.SetActiveScene(loadedScene);
                    TriggerLegacyStart();
                    if (gameplayRoot != null) gameplayRoot.SetActive(true);
                    if (entranceRoot != null) entranceRoot.SetActive(false);
                    return;
                }
                if (entranceRoot != null)
                    DontDestroyOnLoad(entranceRoot);
                SceneManager.sceneLoaded += OnGameplaySceneLoaded;
                SceneManager.LoadScene(requestedScenePath);
                return;
            }
            TriggerLegacyStart();
            if (gameplayRoot != null) gameplayRoot.SetActive(true);
            if (entranceRoot != null) entranceRoot.SetActive(false);
        }

        private void OnGameplaySceneLoaded(UnityEngine.SceneManagement.Scene scene, LoadSceneMode mode)
        {
            SceneManager.sceneLoaded -= OnGameplaySceneLoaded;
            TriggerLegacyStart();
            if (gameplayRoot != null) gameplayRoot.SetActive(true);
            if (entranceRoot != null) Destroy(entranceRoot);
        }

        private void OnDestroy()
        {
            SceneManager.sceneLoaded -= OnGameplaySceneLoaded;
        }

        private void TriggerLegacyStart()
        {
            var target = FindLegacyStartObject();
            if (target == null) return;
            var button = target.GetComponents<Component>().FirstOrDefault(component =>
                component != null && component.GetType().FullName == "UnityEngine.UI.Button");
            var onClick = button?.GetType().GetProperty("onClick")?.GetValue(button, null);
            onClick?.GetType().GetMethod("Invoke", Type.EmptyTypes)?.Invoke(onClick, null);
            target.SetActive(false);
        }

        private GameObject FindLegacyStartObject()
        {
            var path = string.IsNullOrWhiteSpace(legacyStartButtonPath)
                ? "Canvas/MenuPanel/Start"
                : legacyStartButtonPath.Trim();
            var direct = GameObject.Find(path);
            if (direct != null) return direct;
            return Resources.FindObjectsOfTypeAll<GameObject>().FirstOrDefault(candidate =>
                candidate != null && candidate.scene.IsValid() && candidate.scene.isLoaded &&
                string.Equals(candidate.name, "Start", StringComparison.OrdinalIgnoreCase) &&
                candidate.GetComponents<Component>().Any(component =>
                    component != null && component.GetType().FullName == "UnityEngine.UI.Button"));
        }
    }
}
