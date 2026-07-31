using UnityEngine;
using UnityEngine.EventSystems;

namespace AIEngineer.Runtime
{
    public sealed class SettingsPanelButtonAction : MonoBehaviour, IPointerClickHandler
    {
        public GameObject panel;

        public void OnPointerClick(PointerEventData eventData)
        {
            if (panel != null) panel.SetActive(!panel.activeSelf);
        }
    }
}
