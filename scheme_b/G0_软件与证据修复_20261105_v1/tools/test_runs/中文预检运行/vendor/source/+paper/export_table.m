function export_table(T,outdir,stem)
%EXPORT_TABLE CSV is numerical authority; Markdown and LaTeX are generated.
writetable(T,fullfile(outdir,[stem '.csv']));headers=T.Properties.VariableNames;
md=['| ' strjoin(headers,' | ') ' |' newline '| ' strjoin(repmat({'---'},1,width(T)),' | ') ' |' newline];
tex=['% Generated table. Full-precision values are in the matching CSV.' newline...
    '\begin{tabular}{' repmat('l',1,width(T)) '}' newline '\hline' newline...
    strjoin(cellfun(@latex_escape,headers,'UniformOutput',false),' & ') ' \\' newline '\hline' newline];
for i=1:height(T)
    cells=cell(1,width(T));for j=1:width(T)
        value=T{i,j};if iscell(value),value=value{1};end
        if isnumeric(value)||islogical(value),cells{j}=sprintf('%.12g',value);else,cells{j}=char(string(value));end
    end
    md=[md '| ' strjoin(strrep(cells,'|','\|'),' | ') ' |' newline]; %#ok<AGROW>
    tex=[tex strjoin(cellfun(@latex_escape,cells,'UniformOutput',false),' & ') ' \\' newline]; %#ok<AGROW>
end
tex=[tex '\hline' newline '\end{tabular}' newline];
repro.write_text(fullfile(outdir,[stem '.md']),md);repro.write_text(fullfile(outdir,[stem '.tex']),tex);
end
function s=latex_escape(s)
s=strrep(s,'\','\textbackslash{}');s=strrep(s,'_','\_');s=strrep(s,'&','\&');s=strrep(s,'%','\%');s=strrep(s,'#','\#');
end
