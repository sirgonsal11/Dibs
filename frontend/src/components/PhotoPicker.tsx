import { useEffect, useState } from "react";

interface Props {
  label: string;
  file: File | null;
  onChange: (file: File | null) => void;
}

/** On a phone the camera opens; on a laptop it is a file picker. */
export function PhotoPicker({ label, file, onChange }: Props) {
  const [preview, setPreview] = useState<string | null>(null);

  useEffect(() => {
    if (!file) {
      setPreview(null);
      return;
    }
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  return (
    <div className="space-y-2">
      <label htmlFor="photo" className="block text-sm font-medium text-stone-700">
        {label}
      </label>
      {preview && (
        <img src={preview} alt="Chosen photo" className="max-h-64 w-full rounded-lg object-cover" />
      )}
      <input
        id="photo"
        type="file"
        accept="image/*"
        capture="environment"
        aria-required="true"
        onChange={(event) => onChange(event.target.files?.[0] ?? null)}
        className="block w-full text-sm text-stone-700 file:mr-3 file:rounded-lg file:border-0 file:bg-teal-700 file:px-4 file:py-3 file:font-semibold file:text-white"
      />
    </div>
  );
}
