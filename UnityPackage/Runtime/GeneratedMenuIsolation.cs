using System.Collections.Generic;
using UnityEngine;

namespace AIEngineer.Runtime
{
    /// <summary>
    /// Keeps an additive entrance menu independent from legacy gameplay HUDs.
    /// Other loaded scene canvases are restored immediately before gameplay.
    /// </summary>
    public sealed class GeneratedMenuIsolation : MonoBehaviour
    {
        public bool isolateOtherCanvases = true;

        private readonly List<Canvas> suppressedCanvases = new List<Canvas>();

        private void OnEnable()
        {
            if (!isolateOtherCanvases) return;
            suppressedCanvases.Clear();
            foreach (var canvas in Resources.FindObjectsOfTypeAll<Canvas>())
            {
                if (canvas == null || !canvas.enabled || !canvas.gameObject.scene.IsValid() || !canvas.gameObject.scene.isLoaded)
                    continue;
                if (canvas.transform == transform || canvas.transform.IsChildOf(transform))
                    continue;
                canvas.enabled = false;
                suppressedCanvases.Add(canvas);
            }
        }

        public void Release()
        {
            foreach (var canvas in suppressedCanvases)
            {
                if (canvas != null) canvas.enabled = true;
            }
            suppressedCanvases.Clear();
        }

        private void OnDisable() => Release();
        private void OnDestroy() => Release();
    }
}
