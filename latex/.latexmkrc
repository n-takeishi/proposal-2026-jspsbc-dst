# Keep generated bibliography data and standalone figures current even while
# `latexmk -pvc` is running.  The Makefile remains the single source of the
# actual generation commands.
add_cus_dep('bib', 'tex', 0, 'make_bibliography_tex');
sub make_bibliography_tex {
    return system('make', '--no-print-directory', "$_[0].tex");
}

add_cus_dep('ltx', 'pdf', 0, 'make_standalone_pdf');
sub make_standalone_pdf {
    return system('make', '--no-print-directory', "$_[0].pdf");
}
