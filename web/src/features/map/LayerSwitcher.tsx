"use client";
/** Exclusive fill layer (radio group, DESIGN §7.2) and the ZBS outline toggle. */
import { useId } from "react";
import { Checkbox } from "@/components/ui/checkbox";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import mapCopy from "@/copy/es/map.json";
import { LAYERS, type Layer } from "@/lib/url-state";

const copy = { map: mapCopy };

const text = copy.map.layers;

interface Props {
  capa: Layer;
  zbs: boolean;
  onLayer: (capa: Layer) => void;
  onZbs: (zbs: boolean) => void;
}

export function LayerSwitcher({ capa, zbs, onLayer, onZbs }: Props) {
  const id = useId();
  return (
    <fieldset className="min-w-0 space-y-2">
      <legend className="text-sm font-semibold">{text.legend}</legend>
      <RadioGroup
        value={capa}
        onValueChange={(value) => onLayer(value as Layer)}
        className="flex flex-wrap gap-x-4 gap-y-1"
        aria-label={text.legend}
      >
        {LAYERS.map((layer) => (
          <label
            key={layer}
            htmlFor={`${id}-${layer}`}
            className="flex min-h-6 cursor-pointer items-center gap-2 text-sm data-[checked=true]:font-semibold"
            data-checked={capa === layer}
          >
            <RadioGroupItem value={layer} id={`${id}-${layer}`} />
            {text[layer]}
          </label>
        ))}
      </RadioGroup>
      <label htmlFor={`${id}-zbs`} className="flex min-h-6 cursor-pointer items-center gap-2 text-sm">
        <Checkbox id={`${id}-zbs`} checked={zbs} onCheckedChange={(checked) => onZbs(checked === true)} />
        {text.zbs}
      </label>
    </fieldset>
  );
}
