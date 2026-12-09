/*
 * Copyright © 2021 J. Steven Perry
 * All rights reserved.
 */

package com.jstevenperry.sportsnet.nfl.persistence;

import com.jstevenperry.sportsnet.framework.model.TournamentParticipant;
import com.jstevenperry.sportsnet.framework.persistence.AbstractTournamentParticipantCsvDao;
import com.jstevenperry.sportsnet.framework.util.AbstractNetworkUtils;
import com.jstevenperry.sportsnet.nfl.config.SportsnetProperties;
import com.jstevenperry.sportsnet.nfl.model.NflSeasonData;
import com.jstevenperry.sportsnet.nfl.util.NflUtils;
import org.apache.commons.lang3.StringUtils;

public class NflTournamentParticipantFlatFileDao extends AbstractTournamentParticipantCsvDao<NflSeasonData> {
    private final SportsnetProperties sportsnetProperties;

    public NflTournamentParticipantFlatFileDao(final AbstractNetworkUtils networkUtils,
                                               final SportsnetProperties sportsnetProperties) {
        super(networkUtils, sportsnetProperties);
        this.sportsnetProperties = sportsnetProperties;
    }

    @Override
    protected String getSportsSpecificUrl() {
        return sportsnetProperties.getSportsnetNflUri();
    }

    /**
     * The names of the tournament participant data files managed by the resource service
     * and are stored here as an optimization.
     * <p>
     * Reading this information from the resource
     * service dynamically is potentially very expensive, though it would probably be a
     * good idea to move the hardcoded names to the resource service at some point,
     * just to make things cleaner (and damn the performance hit!).
     */
    @Override
    protected String[][] getDataFileNames() {
        return new String[][]{
                {"2009", "2009-2010-tournament_result.csv"},
                {"2010", "2010-2011-tournament_result.csv"},
                {"2011", "2011-2012-tournament_result.csv"},
                {"2012", "2012-2013-tournament_result.csv"},
                {"2013", "2013-2014-tournament_result.csv"},
                {"2014", "2014-2015-tournament_result.csv"},
                {"2015", "2015-2016-tournament_result.csv"},
                {"2016", "2016-2017-tournament_result.csv"},
                {"2017", "2017-2018-tournament_result.csv"},
                {"2018", "2018-2019-tournament_result.csv"},
                {"2019", "2019-2020-tournament_result.csv"},
                {"2020", "2020-2021-tournament_result.csv"},
                {"2021", "2021-2022-tournament_result.csv"},
                {"2022", "2022-2023-tournament_result.csv"},
                // TODO: Add results after 2024 Super Bowl
                // TODO: Add results after 2025 Super Bowl
        };
    }

    @Override
    public Integer getNumberOfOutputs() {
        return 6;
    }

    @Override
    protected TournamentParticipant parseLine(final Integer year, final String[] line) {
        TournamentParticipant ret = new TournamentParticipant();
        ret.setYear(year);
        ret.setTeamName(NflUtils.toStandardTeamName(StringUtils.remove(StringUtils.remove(StringUtils.trim(line[0]), '*'), '.')));
        ret.setNumberOfVictories(Integer.parseInt(line[1]));
        return ret;
    }
}
