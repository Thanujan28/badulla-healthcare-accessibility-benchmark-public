[out:xml][timeout:90];
area["name:en"="Badulla District"]["boundary"="administrative"]->.searchArea;
(
  way["highway"](area.searchArea);
);
(._;>;);
out meta;