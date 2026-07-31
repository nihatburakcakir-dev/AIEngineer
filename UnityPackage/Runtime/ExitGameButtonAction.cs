using UnityEngine;
using UnityEngine.EventSystems;

namespace AIEngineer.Runtime
{
    /// <summary>Runtime action for the generated KAPAT button.</summary>
    public sealed class ExitGameButtonAction : MonoBehaviour, IPointerClickHandler
    {
        public void OnPointerClick(PointerEventData eventData) => Quit();

        public void Quit()
        {
            Application.Quit();
        }
    }
}
