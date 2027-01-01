The search page includes three tabs that allow exploring the contents of uploaded studies:

- "**Study search**" lets you find studies by textual queries, or by the strains and metabolites included in them. You can also scroll through studies without a query to explore the ones that are available.
- "**Advanced study search**" is a page where you can build a complex query to find specific studies of interest based on a variety of parameters.
- "**Data search**" returns experiments instead of studies and lets you narrow down on specific types of measurements you're interested in.

## Study search

On this page, by default, you can see the 10 latest studies uploaded. You can scroll down and click "Load more" to keep exploring older studies. You can start typing a specific search query to find studies based on their title or description, or based on the strains and metabolites they include.

<p>
    <div style="width: 100%; text-align: center">
    <img style="width: 80%; margin: 0 auto;" title="Form components" src="/static/images/help/searching/search-form-1.png" />
    </div>
</p>

If you have a specific study ID like "[SMGDB00000003](https://mgrowthdb.gbiomed.kuleuven.be/study/SMGDB00000003/)", you can enter that to find the single study that has that identifier. If you happen to know the numeric identifier, you can simply type it in without the leading zeroes, like "smgdb3":

<p>
    <div style="width: 100%; text-align: center">
    <img style="width: 80%; margin: 0 auto;" title="Form components" src="/static/images/help/searching/search-form-2.png" />
    </div>
</p>

You can also search by a study's **project**, or the microbial **strains** or **metabolites** that were used in a study. You can paste a project ID like "[PMGDB000003](https://mgrowthdb.gbiomed.kuleuven.be/project/PMGDB000003/)" to find this project's study, or you can enter an experiment ID like "[EMGDB000000042](https://mgrowthdb.gbiomed.kuleuven.be/experiment/EMGDB000000042/)" to find its parent study.

When searching by microbial strain, the shown designations are the ones that NCBI uses. If you pick a species or genus, studies with strains descendant from that taxon will also be found. As an example, you can pick "Roseburia intestinalis" from the drop-down and you will also get results for "Roseburia intestinalis L1-82".

Clicking on the "Search" button will load the page with the query and update the browser's URL, letting you send your search to someone else or bookmark it for later.

These types of search queries are also available through the [API](https://mgrowthdb.readthedocs.io/en/latest/api.html#search).

## Advanced study search

In this tab, you can add multiple different clauses to your search, combined with "AND", "OR", or "NOT" logical operators to describe more specifically what study you're looking for. It can be a slower process to build up a query like that, but if you have exact filtering criteria, you might find it beneficial.

<p>
    <div style="width: 100%; text-align: center">
    <img style="width: 80%; margin: 0 auto;" title="Advanced study search form" src="/static/images/help/searching/advanced-search-form.png" />
    </div>
</p>

## Data search

When searching for data, there are multiple filters that can be used to control the results. Leaving any of the inputs in their default state will result in applying no filter on that property.

<p>
    <div style="width: 100%; text-align: center">
    <img style="width: 80%; margin: 0 auto;" title="Data search form" src="/static/images/help/searching/data-search.png" />
    </div>
</p>

- "**Measurement types**" controls what kinds of measurements are shown. The checkboxes control the three big types of community-level, strain-level, or metabolite measurements, while the techniques input allows a more fine-grained selection based on the specific measurement technique like flow cytometry or optical density.
- "**Experiment properties**" lets you query by fields sets on the experiment level like cultivation mode ("batch", "chemostat", etc.) or community size. You can use the dropdowns to determine what kind of query to apply. For instance, you can select experiments with an exact community size to find monocultures (community size equal to 1), or select a minimum community size to look for experiments with larger communities.
- "**Strain filters**" let you find experiments that include any of the given strains. It works the same way as with the study search described above. The checkbox "Only show selected strains" will hide measurements of other strains in the found experiments.
- "**Metabolite filters**"" let you find experiments where a certain metabolite has been measured. You can additionally specify whether you're looking for an increase or decrease in the metabolite between the first and last time point. This can be useful if you're looking for strains that produce or consume a certain metabolite. Like with strains, the checkbox will hide other metabolites measured in the same experiment.

Once you've narrowed down experiments with the data you're looking for, you can batch-download the visible results or add them to the "Compare" view for further investigation. You can also click on them individually to explore the experiments and their studies.

The order of results can be controlled by the "search settings" fields, but depending on the filters, the search may be ordered in a different way to communicate the results better: Searching for a community size greater or less than a particular value will order the results in increasing or decreasing order, respectively, to allow you to find sizes closer to your request first. At the time of writing this documentation, this feature is still being actively developed and we may implement additional ordering changes depending on technical feasibility.
