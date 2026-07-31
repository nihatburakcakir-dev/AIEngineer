using UnityEngine;
using UnityEngine.EventSystems;

namespace AIEngineer.Runtime
{
    /// <summary>Consistent local click feedback for generated menu buttons.</summary>
    [RequireComponent(typeof(AudioSource))]
    public sealed class UiButtonAudioFeedback : MonoBehaviour, IPointerClickHandler
    {
        public AudioClip clickClip;
        [Range(0f, 1f)] public float volume = 0.72f;

        private AudioSource source;

        private void Awake()
        {
            source = GetComponent<AudioSource>();
            source.playOnAwake = false;
            source.loop = false;
            source.spatialBlend = 0f;
        }

        public void OnPointerClick(PointerEventData eventData)
        {
            if (source != null && clickClip != null)
                source.PlayOneShot(clickClip, volume);
        }
    }
}
